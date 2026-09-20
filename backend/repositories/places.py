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


class PlaceQueryRepository:
    """화면 조회용 읽기 전용 접근. 목록·지도·랭킹은 place_latest 조인 한 번으로 끝낸다."""

    def __init__(self, database: Database):
        self.database = database

    def list_with_latest(
        self,
        region_code: str,
        *,
        categories: tuple[str, ...] = (),
        query: str = "",
    ) -> list[dict]:
        conditions = ["p.region_code = %s", "p.enabled"]
        params: list[object] = [region_code]
        if categories:
            conditions.append("p.category = ANY(%s)")
            params.append(list(categories))
        if query:
            conditions.append("(p.name ILIKE %s OR coalesce(p.name_en, '') ILIKE %s)")
            params.extend([f"%{query}%", f"%{query}%"])
        with self.database.connection() as connection:
            return connection.execute(
                f"""SELECT p.id, p.external_code, p.name, p.name_en, p.category,
                           p.lat, p.lng, p.tier,
                           l.observed_at, l.collected_at, l.crowd_level, l.crowd_label,
                           l.ppltn_min, l.ppltn_max, l.summary
                    FROM crowd_now.places p
                    LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                    WHERE {" AND ".join(conditions)}
                    ORDER BY p.tier, p.name""",
                tuple(params),
            ).fetchall()

    def get_detail(self, place_id: int) -> dict | None:
        """장소, 최신 요약, 최신 스냅샷 본문, 마지막 full 스냅샷 본문을 한 번에 읽는다."""
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT p.id, p.region_code, p.external_code, p.name, p.name_en,
                          p.category, p.lat, p.lng, p.tier,
                          r.attribution, r.capabilities,
                          l.observed_at, l.collected_at, l.crowd_level, l.crowd_label,
                          l.ppltn_min, l.ppltn_max,
                          s.crowd_message, s.demographics,
                          f.observed_at AS detail_observed_at,
                          f.collected_at AS detail_collected_at,
                          f.weather, f.air, f.traffic, f.parking, f.transit, f.bike, f.commercial
                   FROM crowd_now.places p
                   JOIN crowd_now.regions r ON r.code = p.region_code
                   LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                   LEFT JOIN crowd_now.place_snapshots s ON s.id = l.snapshot_id
                   LEFT JOIN crowd_now.place_snapshots f ON f.id = l.full_snapshot_id
                   WHERE p.id = %s AND p.enabled""",
                (place_id,),
            ).fetchone()

    def forecasts(self, place_id: int) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT forecast_at, crowd_level, crowd_label, ppltn_min, ppltn_max
                   FROM crowd_now.place_forecasts
                   WHERE place_id = %s
                   ORDER BY forecast_at""",
                (place_id,),
            ).fetchall()

    def events(self, place_id: int, *, seen_after: datetime) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT name, period_text, starts_on, ends_on, venue, lat, lng,
                          is_free, url, thumbnail_url
                   FROM crowd_now.events
                   WHERE place_id = %s AND last_seen_at >= %s
                   ORDER BY coalesce(starts_on, current_date), name""",
                (place_id, seen_after),
            ).fetchall()

    def history(
        self,
        place_id: int,
        *,
        start: datetime,
        end: datetime,
        step: str,
    ) -> list[dict]:
        if step == "hour":
            sql = """SELECT date_trunc('hour', observed_at) AS at,
                            round(avg(crowd_level))::int AS crowd_level,
                            round(avg(ppltn_min))::int AS ppltn_min,
                            round(avg(ppltn_max))::int AS ppltn_max
                     FROM crowd_now.place_snapshots
                     WHERE place_id = %s AND observed_at >= %s AND observed_at < %s
                     GROUP BY 1 ORDER BY 1"""
        else:
            sql = """SELECT DISTINCT ON (observed_at)
                            observed_at AS at, crowd_level, ppltn_min, ppltn_max
                     FROM crowd_now.place_snapshots
                     WHERE place_id = %s AND observed_at >= %s AND observed_at < %s
                     ORDER BY observed_at, kind DESC"""
        with self.database.connection() as connection:
            return connection.execute(sql, (place_id, start, end)).fetchall()
