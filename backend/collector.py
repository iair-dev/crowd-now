import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from backend.config import Settings
from backend.db import Database, from_settings
from backend.logging import configure_logging
from backend.providers.base import Provider
from backend.providers.registry import get_provider
from backend.repositories.ops import OpsRepository
from backend.repositories.places import PlaceScheduleRepository
from backend.repositories.snapshots import ObservationStore, SnapshotRepository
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
        self.logger = logging.getLogger("backend.collector")

    async def cycle(self) -> RunResult:
        now = self.clock()
        schedules = await self._provider_schedules()
        plan = self.planner.plan(
            schedules,
            self._quota(now),
            now,
        )
        result = await self.runner.run(plan)
        retention = self.jobs.run_due(self.clock())
        if retention:
            self.logger.info("보존 정책 정리 완료", extra={"retention": retention})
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
    )
    return CollectorRuntime(database, provider, collector)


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
