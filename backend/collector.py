import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from backend.config import Settings
from backend.db import Database, from_settings
from backend.logging import configure_logging
from backend.providers.base import Provider
from backend.providers.registry import get_provider
from backend.repositories.baseline import BaselineRepository
from backend.repositories.culture import CultureRepository
from backend.repositories.ops import OpsRepository
from backend.repositories.places import PlaceScheduleRepository
from backend.repositories.snapshots import ObservationStore, SnapshotRepository
from backend.scheduling.culture import CultureSync
from backend.scheduling.jobs import MaintenanceJobs
from backend.scheduling.planner import CollectionKind, Planner
from backend.scheduling.runner import Runner, RunResult


def utc_now() -> datetime:
    return datetime.now(UTC)


class Collector:
    def __init__(
        self,
        *,
        provider: Provider,
        planner: Planner,
        operations: OpsRepository,
        schedules: PlaceScheduleRepository,
        runner: Runner,
        jobs: MaintenanceJobs,
        daily_quota: int,
        timezone: str,
        tick_seconds: int = 30,
        clock: Callable[[], datetime] = utc_now,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        culture: CultureSync | None = None,
    ):
        self.provider = provider
        self.planner = planner
        self.operations = operations
        self.schedules = schedules
        self.runner = runner
        self.jobs = jobs
        self.daily_quota = daily_quota
        self.timezone = timezone
        self.tick_seconds = tick_seconds
        self.clock = clock
        self.sleep = sleep
        self.culture = culture
        self.logger = logging.getLogger("backend.collector")

    async def cycle(self) -> RunResult:
        now = self.clock()
        schedules = await self._provider_schedules()
        plan = self.planner.plan(
            schedules,
            self._quota(now),
            now,
        )
        started = time.monotonic()
        result = await self.runner.run(plan)
        # 할 일이 없는 tick이 대부분이다. 실제로 호출한 회차만 남겨 로그를 읽을 수 있게 둔다.
        if result.requested:
            self.logger.info(
                "수집 회차 완료",
                extra={
                    "provider": self.provider.code,
                    "requested": result.requested,
                    "succeeded": result.succeeded,
                    "failed": result.failed,
                    "quota_used": result.quota_attempts,
                    "duration_ms": round((time.monotonic() - started) * 1000),
                },
            )
        # 기준선 계산은 수십 초 걸린다. 이벤트 루프를 막지 않도록 스레드에서 돌린다.
        retention = await asyncio.to_thread(self.jobs.run_due, self.clock())
        if retention:
            summary = (
                f"스냅샷 {retention.snapshots} 행사 {retention.events} 실행 {retention.collect_runs}"
                f" 기준선 {retention.baselines}"
            )
            self.logger.info("보존 정책 정리 완료", extra={"retention": summary})
        if self.culture is not None:
            try:
                synced = await self.culture.run_due(self.clock())
            except Exception as error:
                # 행사 보완 정보가 늦어져도 혼잡도 수집은 계속한다.
                self.logger.warning("문화행사 정보 동기화 실패", extra={"error": str(error)})
            else:
                if synced is not None:
                    self.logger.info("문화행사 정보 동기화 완료", extra={"culture_events": synced})
        return result

    async def collect_once(self, *, kind: CollectionKind, limit: int) -> RunResult:
        now = self.clock()
        schedules = await self._provider_schedules()
        plan = self.planner.manual_plan(
            schedules,
            self._quota(now),
            now,
            kind=kind,
            limit=limit,
        )
        return await self.runner.run(plan)

    async def run_forever(self) -> None:
        while True:
            started = asyncio.get_running_loop().time()
            try:
                await self.cycle()
            except Exception:
                self.logger.exception("Collector tick 실패")
            elapsed = asyncio.get_running_loop().time() - started
            await self.sleep(max(0, self.tick_seconds - elapsed))

    def _quota(self, now: datetime):
        return self.operations.quota_state(
            self.provider.code,
            now,
            timezone=self.timezone,
            limit=self.daily_quota,
        )

    async def _provider_schedules(self):
        available = {place.external_code for place in await self.provider.list_places()}
        return [
            place
            for place in self.schedules.list_schedules(self.provider.code)
            if place.external_code in available
        ]


@dataclass(slots=True)
class CollectorRuntime:
    database: Database
    provider: Provider
    collector: Collector

    async def close(self) -> None:
        await self.provider.close()
        self.database.close()


def create_runtime(settings: Settings) -> CollectorRuntime:
    database = from_settings(settings)
    database.open()
    provider = get_provider("seoul", settings)
    operations = OpsRepository(database)
    schedules = PlaceScheduleRepository(database)
    planner = Planner.from_settings(settings)
    runner = Runner(
        provider,
        operations,
        schedules,
        ObservationStore(SnapshotRepository(database)),
        rate_limit_per_sec=settings.seoul_rate_limit_per_sec,
        timezone=settings.tz,
        clock=utc_now,
    )
    jobs = MaintenanceJobs(
        database,
        snapshot_retention_days=settings.snapshot_retention_days,
        timezone=settings.tz,
        baseline=BaselineRepository(database),
    )
    collector = Collector(
        provider=provider,
        planner=planner,
        operations=operations,
        schedules=schedules,
        runner=runner,
        jobs=jobs,
        daily_quota=settings.seoul_daily_quota,
        timezone=settings.tz,
        tick_seconds=settings.collector_tick_seconds,
        culture=_culture_sync(settings, provider, database),
    )
    return CollectorRuntime(database, provider, collector)


def _culture_sync(settings: Settings, provider: Provider, database: Database) -> CultureSync | None:
    client = getattr(provider, "client", None)
    if not settings.seoul_openapi_key.get_secret_value().strip() or client is None:
        return None
    return CultureSync(
        client,
        CultureRepository(database),
        interval=timedelta(hours=settings.seoul_culture_interval_hours),
    )


async def run_collector(settings: Settings | None = None) -> None:
    runtime = create_runtime(settings or Settings())
    try:
        await runtime.collector.run_forever()
    finally:
        await runtime.close()


def main() -> None:
    settings = Settings()
    configure_logging(settings.log_level)
    asyncio.run(run_collector(settings))


if __name__ == "__main__":
    main()
