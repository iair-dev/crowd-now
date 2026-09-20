from datetime import datetime

from backend.db import Database
from backend.scheduling.planner import CollectionTask, PlaceSchedule, next_due_times


class PlaceScheduleRepository:
    def __init__(self, database: Database):
        self.database = database

    def list_schedules(self, provider: str) -> list[PlaceSchedule]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT p.id, p.external_code, p.name, p.tier,
                          p.next_light_at, p.next_full_at, p.enabled
                   FROM crowd_now.places p
                   JOIN crowd_now.regions r ON r.code = p.region_code
                   WHERE r.provider = %s AND r.enabled
                   ORDER BY p.tier, p.name, p.id""",
                (provider,),
            ).fetchall()
        return [PlaceSchedule(**row) for row in rows]

    def mark_success(self, task: CollectionTask, completed_at: datetime) -> None:
        next_light_at, next_full_at = next_due_times(task, completed_at)
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE crowd_now.places
                   SET next_light_at = %s, next_full_at = %s, updated_at = now()
                   WHERE id = %s""",
                (next_light_at, next_full_at, task.place.id),
            )

    def mark_failure(self, task: CollectionTask, retry_at: datetime) -> None:
        next_light_at = task.place.next_light_at
        next_full_at = task.place.next_full_at
        if task.kind == "light":
            next_light_at = retry_at
        else:
            next_full_at = retry_at
            if task.covers_light:
                next_light_at = retry_at
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE crowd_now.places
                   SET next_light_at = %s, next_full_at = %s, updated_at = now()
                   WHERE id = %s""",
                (next_light_at, next_full_at, task.place.id),
            )

    def defer(self, task: CollectionTask, until: datetime) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE crowd_now.places
                   SET next_light_at = GREATEST(next_light_at, %s),
                       next_full_at = GREATEST(next_full_at, %s),
                       updated_at = now()
                   WHERE id = %s""",
                (until, until, task.place.id),
            )
