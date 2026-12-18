"""예보 검증용 조회. 대상 시각마다 그 시각의 관측과, 몇 분 전에 볼 수 있었던 예보·관측을 짝짓는다."""

from datetime import datetime

from backend.db import Database

# 화면은 관측이 120분을 넘거나 수집이 주기의 2배를 넘기면 예보를 숨긴다.
# 검증도 그 시점에 실제로 보였을 값만 대상으로 삼는다.
_COMPARISON_SQL = """
WITH targets AS (
  SELECT DISTINCT place_id, forecast_at AS target_at
  FROM crowd_now.place_forecast_history
  WHERE forecast_at >= %(start)s AND forecast_at < %(end)s
),
actual AS (
  SELECT t.place_id, t.target_at, o.crowd_level
  FROM targets t
  LEFT JOIN LATERAL (
    SELECT s.crowd_level
    FROM crowd_now.place_snapshots s
    WHERE s.place_id = t.place_id
      AND s.observed_at BETWEEN t.target_at - interval '10 minutes'
                            AND t.target_at + interval '10 minutes'
      AND s.crowd_level IS NOT NULL
    ORDER BY abs(extract(epoch FROM s.observed_at - t.target_at)), s.observed_at
    LIMIT 1
  ) o ON true
)
SELECT a.place_id, a.target_at, lead.minutes AS lead_minutes,
       a.crowd_level AS actual_level,
       f.crowd_level AS forecast_level,
       p.crowd_level AS persisted_level
FROM actual a
CROSS JOIN unnest(%(leads)s::integer[]) AS lead(minutes)
LEFT JOIN LATERAL (
  SELECT h.crowd_level
  FROM crowd_now.place_forecast_history h
  WHERE h.place_id = a.place_id
    AND h.forecast_at = a.target_at
    AND h.collected_at <= a.target_at - make_interval(mins => lead.minutes)
    AND h.collected_at > a.target_at - make_interval(mins => lead.minutes) - interval '60 minutes'
    AND h.source_observed_at > a.target_at - make_interval(mins => lead.minutes) - interval '120 minutes'
  ORDER BY h.collected_at DESC, h.source_observed_at DESC
  LIMIT 1
) f ON true
LEFT JOIN LATERAL (
  SELECT s.crowd_level
  FROM crowd_now.place_snapshots s
  WHERE s.place_id = a.place_id
    AND s.collected_at <= a.target_at - make_interval(mins => lead.minutes)
    AND s.observed_at > a.target_at - make_interval(mins => lead.minutes) - interval '120 minutes'
    AND s.observed_at <= a.target_at - make_interval(mins => lead.minutes)
  ORDER BY s.observed_at DESC, s.collected_at DESC
  LIMIT 1
) p ON true
ORDER BY a.target_at, a.place_id, lead.minutes
"""


class ForecastHistoryRepository:
    def __init__(self, database: Database):
        self.database = database

    def comparison_rows(self, start: datetime, end: datetime, leads: list[int]) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                _COMPARISON_SQL, {"start": start, "end": end, "leads": leads}
            ).fetchall()
