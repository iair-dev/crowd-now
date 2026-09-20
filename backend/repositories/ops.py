from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from backend.db import Database
from backend.scheduling.planner import QuotaState


def hour_bucket(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("quota 시각은 timezone-aware datetime이어야 합니다")
    return value.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def day_bounds(value: datetime, timezone: str) -> tuple[datetime, datetime]:
    zone = ZoneInfo(timezone)
    local = value.astimezone(zone)
    start = datetime.combine(local.date(), time.min, tzinfo=zone)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


class OpsRepository:
    def __init__(self, database: Database):
        self.database = database

    def quota_state(
        self,
        provider: str,
        now: datetime,
        *,
        timezone: str,
        limit: int,
    ) -> QuotaState:
        start, end = day_bounds(now, timezone)
        bucket = hour_bucket(now)
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT
                       COALESCE(SUM(used), 0)::integer AS used_today,
                       COALESCE(MAX(used) FILTER (WHERE hour_start = %s), 0)::integer AS used_this_hour
                   FROM crowd_now.provider_quota
                   WHERE provider = %s AND hour_start >= %s AND hour_start < %s""",
                (bucket, provider, start, end),
            ).fetchone()
        return QuotaState(
            limit=limit,
            used_today=row["used_today"],
            used_this_hour=row["used_this_hour"],
        )

    def increment_quota(self, provider: str, at: datetime) -> int:
        with self.database.connection() as connection:
            row = connection.execute(
                """INSERT INTO crowd_now.provider_quota (provider, hour_start, used)
                   VALUES (%s, %s, 1)
                   ON CONFLICT (provider, hour_start) DO UPDATE
                   SET used = crowd_now.provider_quota.used + 1
                   RETURNING used""",
                (provider, hour_bucket(at)),
            ).fetchone()
        return row["used"]

    def start_run(self, provider: str, requested: int, started_at: datetime) -> int:
        with self.database.connection() as connection:
            row = connection.execute(
                """INSERT INTO crowd_now.collect_runs (provider, kind, started_at, requested)
                   VALUES (%s, 'planned', %s, %s)
                   RETURNING id""",
                (provider, started_at, requested),
            ).fetchone()
        return row["id"]

    def finish_run(
        self,
        run_id: int,
        *,
        finished_at: datetime,
        succeeded: int,
        failed: int,
        quota_used_today: int,
        error: str | None,
    ) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE crowd_now.collect_runs
                   SET finished_at = %s, succeeded = %s, failed = %s,
                       quota_used_today = %s, error = %s
                   WHERE id = %s""",
                (finished_at, succeeded, failed, quota_used_today, error, run_id),
            )

    def last_success_at(self, provider: str) -> datetime | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT MAX(finished_at) AS last_success_at
                   FROM crowd_now.collect_runs
                   WHERE provider = %s AND succeeded > 0""",
                (provider,),
            ).fetchone()
        return row["last_success_at"]
