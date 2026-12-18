from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from backend.db import Database
from backend.repositories.baseline import BaselineRepository


@dataclass(frozen=True, slots=True)
class RetentionResult:
    snapshots: int
    events: int
    collect_runs: int
    baselines: int | None = None


class MaintenanceJobs:
    def __init__(
        self,
        database: Database,
        *,
        snapshot_retention_days: int,
        timezone: str,
        batch_size: int = 10_000,
        baseline: BaselineRepository | None = None,
    ):
        self.database = database
        self.snapshot_retention_days = snapshot_retention_days
        self.timezone = ZoneInfo(timezone)
        self.batch_size = batch_size
        self.baseline = baseline
        self.last_retention_date = None

    def run_due(self, now: datetime) -> RetentionResult | None:
        local = now.astimezone(self.timezone)
        if local.time() < time(4, 30) or self.last_retention_date == local.date():
            return None
        result = self.run_retention(now)
        if self.baseline is not None:
            # 정리가 끝난 뒤 오늘 직전 8주로 평소 기준선을 다시 만든다.
            result = RetentionResult(
                result.snapshots,
                result.events,
                result.collect_runs,
                self.baseline.recompute(now),
            )
        self.last_retention_date = local.date()
        return result

    def run_retention(self, now: datetime) -> RetentionResult:
        snapshot_cutoff = now - timedelta(days=self.snapshot_retention_days)
        snapshots = 0
        with self.database.connection() as connection:
            while True:
                cursor = connection.execute(
                    """WITH doomed AS (
                         SELECT s.id FROM crowd_now.place_snapshots s
                         LEFT JOIN crowd_now.place_latest l
                           ON l.snapshot_id = s.id OR l.full_snapshot_id = s.id
                         WHERE s.collected_at < %s AND l.place_id IS NULL
                         ORDER BY s.collected_at
                         LIMIT %s
                       )
                       DELETE FROM crowd_now.place_snapshots s
                       USING doomed WHERE s.id = doomed.id""",
                    (snapshot_cutoff, self.batch_size),
                )
                deleted = max(0, cursor.rowcount)
                snapshots += deleted
                if deleted < self.batch_size:
                    break
            events = connection.execute(
                "DELETE FROM crowd_now.events WHERE last_seen_at < %s",
                (now - timedelta(days=60),),
            ).rowcount
            connection.execute(
                "DELETE FROM crowd_now.place_forecast_history WHERE collected_at < %s",
                (now - timedelta(days=21),),
            )
            collect_runs = connection.execute(
                "DELETE FROM crowd_now.collect_runs WHERE started_at < %s",
                (now - timedelta(days=30),),
            ).rowcount
        return RetentionResult(snapshots, max(0, events), max(0, collect_runs))
