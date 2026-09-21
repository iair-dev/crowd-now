import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from backend.domain.models import PlaceObservation, PlaceSeed
from backend.providers.seoul.client import SeoulApiError
from backend.scheduling.planner import CollectionTask, Plan

DAILY_QUOTA_CODES = frozenset({"ERROR-337"})
DAILY_QUOTA_MARKERS = ("일일", "일별", "트래픽", "할당량")


class RunnerProvider(Protocol):
    code: str

    async def fetch_light(self, place: PlaceSeed) -> PlaceObservation: ...

    async def fetch_full(self, place: PlaceSeed) -> PlaceObservation: ...


class Operations(Protocol):
    def start_run(self, provider: str, requested: int, started_at: datetime) -> int: ...

    def increment_quota(self, provider: str, at: datetime) -> int: ...

    def finish_run(
        self,
        run_id: int,
        *,
        finished_at: datetime,
        succeeded: int,
        failed: int,
        quota_used_today: int,
        error: str | None,
    ) -> None: ...


class Schedules(Protocol):
    def mark_success(self, task: CollectionTask, completed_at: datetime) -> None: ...

    def mark_failure(self, task: CollectionTask, retry_at: datetime) -> None: ...

    def defer(self, task: CollectionTask, until: datetime) -> None: ...


class Observations(Protocol):
    def save(self, task: CollectionTask, observation: PlaceObservation) -> None: ...


@dataclass(frozen=True, slots=True)
class RunResult:
    run_id: int | None
    requested: int
    attempted: int
    succeeded: int
    failed: int
    skipped: int
    quota_attempts: int
    halted_until: datetime | None = None


def is_daily_quota_error(error: Exception) -> bool:
    if not isinstance(error, SeoulApiError):
        return False
    if error.code in DAILY_QUOTA_CODES:
        return True
    message = str(error)
    return "초과" in message and any(marker in message for marker in DAILY_QUOTA_MARKERS)


class Runner:
    def __init__(
        self,
        provider: RunnerProvider,
        operations: Operations,
        schedules: Schedules,
        observations: Observations,
        *,
        rate_limit_per_sec: float = 1,
        timezone: str = "Asia/Seoul",
        clock: Callable[[], datetime],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        deferred_warning_ticks: int = 5,
    ):
        self.provider = provider
        self.operations = operations
        self.schedules = schedules
        self.observations = observations
        self.minimum_interval = 1 / rate_limit_per_sec
        self.timezone = ZoneInfo(timezone)
        self.clock = clock
        self.sleep = sleep
        self.deferred_warning_ticks = deferred_warning_ticks
        self.logger = logging.getLogger("backend.collector")
        self.failure_counts: dict[int, int] = {}
        self.consecutive_provider_failures = 0
        self.deferred_ticks = 0
        self.halted_until: datetime | None = None

    async def run(self, plan: Plan) -> RunResult:
        self._observe_deferred(plan)
        now = self.clock()
        if self.halted_until and now < self.halted_until:
            return RunResult(None, len(plan.tasks), 0, 0, 0, len(plan.tasks), 0, self.halted_until)
        self.halted_until = None
        if not plan.tasks:
            return RunResult(None, 0, 0, 0, 0, 0, 0)

        run_id = self.operations.start_run(self.provider.code, len(plan.tasks), now)
        attempted = succeeded = failed = quota_attempts = 0
        errors = []
        for index, task in enumerate(plan.tasks):
            if index:
                await self.sleep(self.minimum_interval)
            attempted += 1
            attempted_at = self.clock()
            try:
                observation = await self._fetch(task)
            except Exception as error:
                quota_attempts += self._record_quota(attempted_at)
                failed += 1
                errors.append(f"{task.place.external_code}: {error}")
                self._log_failure(task, error)
                stop = self._handle_provider_failure(task, error, attempted_at)
                if stop:
                    for pending in plan.tasks[index:]:
                        self.schedules.defer(pending, self.halted_until)
                    break
                continue

            quota_attempts += self._record_quota(attempted_at)
            self.consecutive_provider_failures = 0
            try:
                self.observations.save(task, observation)
                self.schedules.mark_success(task, self.clock())
            except Exception as error:
                failed += 1
                errors.append(f"{task.place.external_code}: 저장 실패: {error}")
                retry_at = self.clock() + self._backoff(task.place.id)
                self.schedules.mark_failure(task, retry_at)
            else:
                self.failure_counts.pop(task.place.id, None)
                succeeded += 1

        skipped = len(plan.tasks) - attempted
        quota_used_today = plan.quota_used_today + quota_attempts
        self.operations.finish_run(
            run_id,
            finished_at=self.clock(),
            succeeded=succeeded,
            failed=failed,
            quota_used_today=quota_used_today,
            error="; ".join(errors) or None,
        )
        return RunResult(
            run_id,
            len(plan.tasks),
            attempted,
            succeeded,
            failed,
            skipped,
            quota_attempts,
            self.halted_until,
        )

    async def _fetch(self, task: CollectionTask) -> PlaceObservation:
        place = PlaceSeed(
            external_code=task.place.external_code,
            name=task.place.name,
            name_en=None,
            category="",
            lat=0,
            lng=0,
            tier=task.place.tier,
        )
        return await (
            self.provider.fetch_full(place) if task.kind == "full" else self.provider.fetch_light(place)
        )

    def _log_failure(self, task: CollectionTask, error: Exception) -> None:
        """실패는 collect_runs에만 쌓이면 원인을 찾기 어렵다. 장소와 코드를 로그에 남긴다."""
        self.logger.warning(
            "수집 실패: %s",
            error,
            extra={
                "provider": self.provider.code,
                "place_id": task.place.id,
                "kind": task.kind,
                "code": getattr(error, "code", None),
                "http_status": getattr(error, "http_status", None),
            },
        )

    def _handle_provider_failure(self, task: CollectionTask, error: Exception, now: datetime) -> bool:
        self.consecutive_provider_failures += 1
        if is_daily_quota_error(error):
            self.halted_until = self._next_midnight(now)
            self.logger.error("일일 호출 한도 초과로 수집 중단", extra={"provider": self.provider.code})
            return True
        retry_at = now + self._backoff(task.place.id)
        self.schedules.mark_failure(task, retry_at)
        if self.consecutive_provider_failures >= 10:
            self.halted_until = now + timedelta(minutes=15)
            self.logger.error("연속 실패로 Provider 서킷 오픈", extra={"provider": self.provider.code})
            return True
        return False

    def _backoff(self, place_id: int) -> timedelta:
        count = self.failure_counts.get(place_id, 0) + 1
        self.failure_counts[place_id] = count
        return timedelta(minutes=min(2**count, 30))

    def _record_quota(self, attempted_at: datetime) -> int:
        attempts = max(1, int(getattr(self.provider, "last_request_attempts", 1)))
        for _ in range(attempts):
            self.operations.increment_quota(self.provider.code, attempted_at)
        return attempts

    def _next_midnight(self, value: datetime) -> datetime:
        local = value.astimezone(self.timezone)
        return datetime.combine(local.date() + timedelta(days=1), time.min, tzinfo=self.timezone)

    def _observe_deferred(self, plan: Plan) -> None:
        self.deferred_ticks = self.deferred_ticks + 1 if plan.deferred_count else 0
        if self.deferred_ticks == self.deferred_warning_ticks and plan.deferred_count:
            self.logger.warning(
                "수집 예산 부족으로 만기 작업 지연",
                extra={"provider": self.provider.code, "quota_used": plan.quota_used_today},
            )
