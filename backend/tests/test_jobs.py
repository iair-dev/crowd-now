from contextlib import nullcontext
from datetime import UTC, datetime

from backend.scheduling.jobs import MaintenanceJobs, RetentionResult


class Cursor:
    def __init__(self, rowcount):
        self.rowcount = rowcount


class Connection:
    def __init__(self):
        self.counts = iter((1000, 7, 3, 0, 2))
        self.queries = []

    def execute(self, query, params):
        self.queries.append((query, params))
        return Cursor(next(self.counts))


class Database:
    def __init__(self):
        self.value = Connection()

    def connection(self):
        return nullcontext(self.value)


def test_retention_runs_once_after_0430_kst_and_deletes_in_batches():
    database = Database()
    jobs = MaintenanceJobs(
        database,
        snapshot_retention_days=90,
        timezone="Asia/Seoul",
        batch_size=1000,
    )
    before = datetime(2026, 9, 20, 19, 29, tzinfo=UTC)
    due = datetime(2026, 9, 20, 19, 30, tzinfo=UTC)

    assert jobs.run_due(before) is None
    assert jobs.run_due(due) == RetentionResult(1007, 3, 2)
    assert jobs.run_due(due) is None
    assert len(database.value.queries) == 5
    assert "place_forecast_history" in database.value.queries[3][0]
    assert "full_snapshot_id" in database.value.queries[0][0]


def test_baseline_is_recomputed_after_retention_once_a_day():
    class Baseline:
        def __init__(self):
            self.calls = []

        def recompute(self, now):
            self.calls.append(now)
            return 20_328

    recorder = Baseline()
    jobs = MaintenanceJobs(
        Database(),
        snapshot_retention_days=90,
        timezone="Asia/Seoul",
        batch_size=1000,
        baseline=recorder,
    )
    due = datetime(2026, 9, 20, 19, 30, tzinfo=UTC)

    assert jobs.run_due(due) == RetentionResult(1007, 3, 2, 20_328)
    assert jobs.run_due(due) is None
    assert recorder.calls == [due]
