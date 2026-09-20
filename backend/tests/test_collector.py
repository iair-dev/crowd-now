from datetime import datetime, timedelta

from backend.collector import Collector
from backend.domain.models import PlaceSeed
from backend.domain.time import KST
from backend.scheduling.planner import PlaceSchedule, Planner, QuotaState
from backend.scheduling.runner import RunResult

NOW = datetime(2026, 9, 21, 12, 0, tzinfo=KST)


class Provider:
    code = "seoul_citydata"

    async def list_places(self):
        return [PlaceSeed("POI001", "장소 1", None, "", 0, 0, 1)]


class Schedules:
    def list_schedules(self, provider):
        assert provider == "seoul_citydata"
        return [
            PlaceSchedule(
                place_id,
                f"POI{place_id:03d}",
                f"장소 {place_id}",
                1,
                NOW - timedelta(minutes=1),
                NOW + timedelta(minutes=1),
            )
            for place_id in (1, 2)
        ]


class Operations:
    def quota_state(self, provider, now, *, timezone, limit):
        assert (provider, now, timezone, limit) == ("seoul_citydata", NOW, "Asia/Seoul", 1000)
        return QuotaState(limit=0, used_today=0)


class Runner:
    async def run(self, plan):
        self.plan = plan
        return RunResult(None, len(plan.tasks), 0, 0, 0, len(plan.tasks), 0)


class Jobs:
    def run_due(self, now):
        self.now = now
        return None


async def test_cycle_filters_database_schedules_by_provider_places():
    runner = Runner()
    jobs = Jobs()
    collector = Collector(
        provider=Provider(),
        planner=Planner(
            light_interval={1: timedelta(minutes=30)},
            full_interval={1: timedelta(0)},
        ),
        operations=Operations(),
        schedules=Schedules(),
        runner=runner,
        jobs=jobs,
        daily_quota=1000,
        timezone="Asia/Seoul",
        clock=lambda: NOW,
    )

    await collector.cycle()

    assert [task.place.external_code for task in runner.plan.tasks] == ["POI001"]
    assert jobs.now == NOW
