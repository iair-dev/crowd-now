from collections import deque
from datetime import datetime, timedelta

import pytest

from backend.domain.models import PlaceObservation
from backend.domain.time import KST
from backend.providers.seoul.client import SeoulApiError
from backend.scheduling.planner import PlaceSchedule, Planner, QuotaState
from backend.scheduling.runner import Runner

NOW = datetime(2026, 9, 20, 14, 0, tzinfo=KST)


def observation() -> PlaceObservation:
    return PlaceObservation(
        observed_at=NOW,
        crowd_level=1,
        crowd_label="여유",
        crowd_message=None,
        ppltn_min=100,
        ppltn_max=200,
    )


def schedule(place_id: int, *, full_due: bool = False) -> PlaceSchedule:
    return PlaceSchedule(
        id=place_id,
        external_code=f"POI{place_id:03d}",
        name=f"장소 {place_id}",
        tier=1,
        next_light_at=NOW - timedelta(minutes=1),
        next_full_at=NOW - timedelta(minutes=1) if full_due else NOW + timedelta(minutes=1),
    )


def make_plan(places: list[PlaceSchedule], quota: QuotaState | None = None):
    return Planner(
        light_interval={1: timedelta(minutes=5)},
        full_interval={1: timedelta(minutes=10)},
    ).plan(places, quota or QuotaState(limit=0, used_today=0), NOW)


class FakeProvider:
    code = "seoul_citydata"

    def __init__(self, responses):
        self.responses = deque(responses)
        self.calls = []

    async def fetch_light(self, place):
        return await self._fetch("light", place)

    async def fetch_full(self, place):
        return await self._fetch("full", place)

    async def _fetch(self, kind, place):
        self.calls.append((kind, place.external_code))
        value = self.responses.popleft()
        if isinstance(value, Exception):
            raise value
        return value


class FakeOperations:
    def __init__(self):
        self.increments = []
        self.finished = []

    def start_run(self, provider, requested, started_at):
        self.started = (provider, requested, started_at)
        return 7

    def increment_quota(self, provider, at):
        self.increments.append((provider, at))
        return len(self.increments)

    def finish_run(self, run_id, **values):
        self.finished.append((run_id, values))


class FakeSchedules:
    def __init__(self):
        self.successes = []
        self.failures = []
        self.deferrals = []

    def mark_success(self, task, completed_at):
        self.successes.append((task, completed_at))

    def mark_failure(self, task, retry_at):
        self.failures.append((task, retry_at))

    def defer(self, task, until):
        self.deferrals.append((task, until))


class FakeObservations:
    def __init__(self):
        self.saved = []

    def save(self, task, value):
        self.saved.append((task, value))


def make_runner(provider, *, deferred_warning_ticks=5):
    operations = FakeOperations()
    schedules = FakeSchedules()
    observations = FakeObservations()
    sleeps = []

    async def sleep(seconds):
        sleeps.append(seconds)

    runner = Runner(
        provider,
        operations,
        schedules,
        observations,
        rate_limit_per_sec=1,
        timezone="Asia/Seoul",
        clock=lambda: NOW,
        sleep=sleep,
        deferred_warning_ticks=deferred_warning_ticks,
    )
    return runner, operations, schedules, observations, sleeps


async def test_runner_executes_sequentially_and_records_run():
    provider = FakeProvider([observation(), observation()])
    runner, operations, schedules, observations, sleeps = make_runner(provider)
    plan = make_plan([schedule(1, full_due=True), schedule(2)], QuotaState(limit=1000, used_today=20))

    result = await runner.run(plan)

    assert provider.calls == [("full", "POI001"), ("light", "POI002")]
    assert sleeps == [1]
    assert len(operations.increments) == 2
    assert len(observations.saved) == 2
    assert len(schedules.successes) == 2
    assert result.succeeded == 2
    assert result.failed == 0
    assert operations.finished[0][1]["quota_used_today"] == 22


async def test_failures_move_due_time_with_exponential_backoff():
    provider = FakeProvider([RuntimeError("실패 1"), RuntimeError("실패 2")])
    runner, _, schedules, _, _ = make_runner(provider)
    plan = make_plan([schedule(1)])

    await runner.run(plan)
    await runner.run(plan)

    assert schedules.failures[0][1] == NOW + timedelta(minutes=2)
    assert schedules.failures[1][1] == NOW + timedelta(minutes=4)


async def test_runner_records_every_internal_http_retry_in_quota():
    provider = FakeProvider([SeoulApiError("HTTP 429", http_status=429, retryable=True)])
    provider.last_request_attempts = 3
    runner, operations, _, _, _ = make_runner(provider)

    result = await runner.run(make_plan([schedule(1)], QuotaState(limit=1000, used_today=20)))

    assert result.attempted == 1
    assert result.quota_attempts == 3
    assert len(operations.increments) == 3
    assert operations.finished[0][1]["quota_used_today"] == 23


async def test_daily_quota_error_halts_until_kst_midnight():
    error = SeoulApiError("일별 트래픽 제한을 넘었습니다", code="ERROR-337")
    provider = FakeProvider([error, observation()])
    runner, operations, schedules, _, _ = make_runner(provider)
    plan = make_plan([schedule(1), schedule(2)])

    result = await runner.run(plan)

    midnight = datetime(2026, 9, 21, 0, 0, tzinfo=KST)
    assert result.attempted == 1
    assert result.skipped == 1
    assert result.halted_until == midnight
    assert [until for _, until in schedules.deferrals] == [midnight, midnight]
    assert len(operations.increments) == 1


async def test_circuit_opens_after_ten_consecutive_provider_failures():
    provider = FakeProvider([RuntimeError("장애")] * 11)
    runner, _, schedules, _, sleeps = make_runner(provider)
    plan = make_plan([schedule(index) for index in range(1, 12)])

    result = await runner.run(plan)

    assert result.attempted == 10
    assert result.skipped == 1
    assert result.halted_until == NOW + timedelta(minutes=15)
    assert len(sleeps) == 9
    assert len(schedules.deferrals) == 2
    assert all(until == NOW + timedelta(minutes=15) for _, until in schedules.deferrals)


async def test_persistent_deferred_tasks_emit_warning(caplog):
    provider = FakeProvider([])
    runner, operations, _, _, _ = make_runner(provider, deferred_warning_ticks=2)
    plan = make_plan([schedule(1)], QuotaState(limit=1000, used_today=1000))

    with caplog.at_level("WARNING", logger="backend.collector"):
        await runner.run(plan)
        await runner.run(plan)

    assert "수집 예산 부족" in caplog.text
    assert not hasattr(operations, "started")


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (SeoulApiError("quota", code="ERROR-337"), True),
        (SeoulApiError("일일 호출 한도 초과", code="UNKNOWN"), True),
        (SeoulApiError("한 요청의 최대 건수 초과", code="ERROR-336"), False),
    ],
)
def test_daily_quota_classification(error, expected):
    from backend.scheduling.runner import is_daily_quota_error

    assert is_daily_quota_error(error) is expected
