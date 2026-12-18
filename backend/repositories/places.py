from datetime import datetime, timedelta

from backend.db import Database
from backend.domain.time import KST
from backend.scheduling.planner import CollectionTask, PlaceSchedule, next_due_times

RECENT_EVENTS = """
    e.place_id = p.id
    AND e.last_seen_at >= GREATEST(l.events_collected_at, %s)
    AND (e.ends_on IS NULL OR e.ends_on >= %s)
"""

# 최신 관측과 같은 요일·시간대의 평소 기준선. dow는 월요일이 0이다.
BASELINE_JOIN = """
    LEFT JOIN crowd_now.place_hourly_baseline b
      ON b.place_id = p.id
     AND b.dow = extract(isodow FROM l.observed_at AT TIME ZONE 'Asia/Seoul')::int - 1
     AND b.hour = extract(hour FROM l.observed_at AT TIME ZONE 'Asia/Seoul')::int
"""
# 도시데이터 행사의 원문 주소에 있는 cultcode로 문화행사 정보를 붙인다.
CULTURE_JOIN = """
    LEFT JOIN crowd_now.culture_events c
      ON c.cultcode = substring(e.url from '[?&]cultcode=([0-9]+)')
"""
EVENT_COLUMNS = """e.external_key, e.name, e.period_text, e.starts_on, e.ends_on, e.venue,
    e.lat, e.lng, COALESCE(e.is_free, c.is_free) AS is_free, e.url, e.thumbnail_url,
    c.fee, c.hours, c.category"""
BASELINE_COLUMNS = """b.median_ppltn AS baseline_median_ppltn,
    b.p25_ppltn AS baseline_p25_ppltn, b.p75_ppltn AS baseline_p75_ppltn,
    b.sample_count AS baseline_weeks, b.avg_level AS baseline_avg_level"""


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
    """화면 조회용 읽기 전용 접근."""

    def __init__(self, database: Database):
        self.database = database

    def list_with_latest(
        self,
        region_code: str,
        *,
        categories: tuple[str, ...] = (),
        query: str = "",
        place_ids: tuple[int, ...] = (),
        now: datetime,
    ) -> list[dict]:
        conditions = ["p.region_code = %s", "p.enabled"]
        params: list[object] = [now - timedelta(hours=24), now.astimezone(KST).date(), region_code]
        if categories:
            conditions.append("p.category = ANY(%s)")
            params.append(list(categories))
        if query:
            conditions.append("(p.name ILIKE %s OR coalesce(p.name_en, '') ILIKE %s)")
            params.extend([f"%{query}%", f"%{query}%"])
        if place_ids:
            conditions.append("p.id = ANY(%s)")
            params.append(list(place_ids))
        with self.database.connection() as connection:
            return connection.execute(
                f"""SELECT p.id, p.external_code, p.name, p.name_en, p.category,
                           p.lat, p.lng, p.tier,
                           l.observed_at, l.collected_at, l.crowd_level, l.crowd_label,
                           l.ppltn_min, l.ppltn_max, l.events_collected_at,
                           f.observed_at AS detail_observed_at,
                           f.collected_at AS detail_collected_at,
                           f.weather->'temp' AS temp,
                           f.weather->'sensible_temp' AS sensible_temp,
                           f.air->'pm10_level' AS pm10_level,
                           f.traffic->'level' AS traffic_level,
                           parking.free AS parking_free,
                           {BASELINE_COLUMNS},
                           (SELECT count(*) FROM crowd_now.events e
                            WHERE {RECENT_EVENTS}) AS event_count
                    FROM crowd_now.places p
                    LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                    LEFT JOIN crowd_now.place_snapshots f ON f.id = l.full_snapshot_id
                    LEFT JOIN LATERAL (
                        SELECT sum(GREATEST(0, lot.capacity - lot.occupied)) AS free
                        FROM jsonb_to_recordset(f.parking->'lots')
                             AS lot(realtime boolean, capacity int, occupied int)
                        WHERE lot.realtime AND lot.capacity >= 0 AND lot.occupied >= 0
                    ) parking ON true
                    {BASELINE_JOIN}
                    WHERE {" AND ".join(conditions)}
                    ORDER BY p.tier, p.name""",
                tuple(params),
            ).fetchall()

    def get_detail(self, place_id: int) -> dict | None:
        """장소, 최신 요약, 최신 스냅샷 본문, 마지막 full 스냅샷 본문을 한 번에 읽는다."""
        with self.database.connection() as connection:
            return connection.execute(
                f"""SELECT p.id, p.region_code, p.external_code, p.name, p.name_en,
                          p.category, p.lat, p.lng, p.tier,
                          r.attribution, r.capabilities,
                          l.observed_at, l.collected_at, l.crowd_level, l.crowd_label,
                          l.ppltn_min, l.ppltn_max, l.events_collected_at,
                          s.crowd_message, s.demographics,
                          f.observed_at AS detail_observed_at,
                          f.collected_at AS detail_collected_at,
                          f.weather, f.air, f.traffic, f.parking, f.transit, f.bike, f.commercial,
                          {BASELINE_COLUMNS}
                   FROM crowd_now.places p
                   JOIN crowd_now.regions r ON r.code = p.region_code
                   LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                   LEFT JOIN crowd_now.place_snapshots s ON s.id = l.snapshot_id
                   LEFT JOIN crowd_now.place_snapshots f ON f.id = l.full_snapshot_id
                   {BASELINE_JOIN}
                   WHERE p.id = %s AND p.enabled""",
                (place_id,),
            ).fetchone()

    def region_forecasts(self, code: str, now: datetime) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT f.place_id, f.forecast_at, f.crowd_level, f.issued_at,
                          p.tier, l.observed_at
                   FROM crowd_now.place_forecasts f
                   JOIN crowd_now.places p ON p.id = f.place_id
                   JOIN crowd_now.place_latest l ON l.place_id = f.place_id
                   WHERE p.region_code = %s AND p.enabled
                     AND f.forecast_at > %s AND f.forecast_at <= %s
                     AND f.crowd_level BETWEEN 1 AND 4""",
                (code, now, now + timedelta(hours=12)),
            ).fetchall()

    def forecasts(self, place_id: int, *, now: datetime) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT forecast_at, crowd_level, crowd_label, ppltn_min, ppltn_max, issued_at
                   FROM crowd_now.place_forecasts
                   WHERE place_id = %s AND forecast_at > %s AND forecast_at <= %s
                   ORDER BY forecast_at""",
                (place_id, now, now + timedelta(hours=12)),
            ).fetchall()

    def events(self, place_id: int, *, now: datetime) -> list[dict]:
        today = now.astimezone(KST).date()
        with self.database.connection() as connection:
            return connection.execute(
                f"""SELECT {EVENT_COLUMNS}
                   FROM crowd_now.places p
                   LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                   JOIN crowd_now.events e ON {RECENT_EVENTS}
                   {CULTURE_JOIN}
                   WHERE p.id = %s
                   ORDER BY CASE WHEN e.starts_on = %s THEN 0
                                 WHEN e.starts_on > %s THEN 1
                                 WHEN e.starts_on IS NOT NULL THEN 2 ELSE 3 END,
                            e.starts_on, e.name""",
                (now - timedelta(hours=24), today, place_id, today, today),
            ).fetchall()

    def region_events(self, code: str, *, now: datetime) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                f"""SELECT {EVENT_COLUMNS}, e.last_seen_at,
                           p.id AS place_id, p.name AS place_name, p.lat AS place_lat, p.lng AS place_lng
                    FROM crowd_now.places p
                    LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                    JOIN crowd_now.events e ON {RECENT_EVENTS}
                    {CULTURE_JOIN}
                    WHERE p.region_code = %s AND p.enabled""",
                (now - timedelta(hours=24), now.astimezone(KST).date(), code),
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
