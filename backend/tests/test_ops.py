from datetime import UTC, datetime
from types import SimpleNamespace

from backend.repositories.ops import OpsRepository, day_bounds, hour_bucket


def test_hour_bucket_uses_current_utc_hour():
    value = datetime(2026, 9, 20, 14, 37, 42, tzinfo=UTC)

    assert hour_bucket(value) == datetime(2026, 9, 20, 14, 0, tzinfo=UTC)


def test_kst_day_bounds_are_converted_to_utc():
    value = datetime(2026, 9, 20, 15, 0, tzinfo=UTC)

    assert day_bounds(value, "Asia/Seoul") == (
        datetime(2026, 9, 20, 15, 0, tzinfo=UTC),
        datetime(2026, 9, 21, 15, 0, tzinfo=UTC),
    )


class FakeCursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self):
        self.query = None
        self.params = None

    def execute(self, query, params):
        self.query = query
        self.params = params
        return FakeCursor({"used_today": 40, "used_this_hour": 20})


class ConnectionContext:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self.connection

    def __exit__(self, *_):
        return None


def test_quota_state_reads_only_current_hour_bucket_for_hourly_usage():
    connection = FakeConnection()
    database = SimpleNamespace(connection=lambda: ConnectionContext(connection))
    repository = OpsRepository(database)
    now = datetime(2026, 9, 20, 15, 37, tzinfo=UTC)

    state = repository.quota_state(
        "seoul_citydata",
        now,
        timezone="Asia/Seoul",
        limit=1000,
    )

    assert state.used_today == 40
    assert state.used_this_hour == 20
    assert "hour_start = %s" in connection.query
    assert connection.params[0] == datetime(2026, 9, 20, 15, 0, tzinfo=UTC)
