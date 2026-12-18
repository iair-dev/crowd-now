"""요일·시간대별 평소 인구 기준선.

최근 8주에서 같은 시각의 중복 관측을 하나로 줄이고, 날짜·시간대마다 중앙값을 주별 대표값으로 삼는다.
대표값의 중앙값과 사분위를 저장한다. 공휴일은 기준에서 뺀다.
"""

from datetime import datetime, time, timedelta

from backend.db import Database
from backend.domain.holidays import KR_HOLIDAYS
from backend.domain.time import KST

WINDOW_WEEKS = 8
#: 날짜·시간대 하나를 그 주의 대표값으로 쓰려면 필요한 최소 관측 수.
MIN_OBSERVATIONS_PER_HOUR = 3

_RECOMPUTE_SQL = """
WITH obs AS (
  SELECT DISTINCT ON (place_id, observed_at)
         place_id, observed_at AT TIME ZONE 'Asia/Seoul' AS local_at,
         (ppltn_min + ppltn_max) / 2.0 AS ppltn, crowd_level
  FROM crowd_now.place_snapshots
  WHERE observed_at >= %(start)s AND observed_at < %(end)s
    AND ppltn_min IS NOT NULL AND ppltn_max IS NOT NULL
  ORDER BY place_id, observed_at, collected_at DESC
),
weekly AS (
  SELECT place_id, local_at::date AS day, extract(hour FROM local_at)::smallint AS hour,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY ppltn) AS ppltn,
         avg(crowd_level) AS level
  FROM obs
  WHERE local_at::date <> ALL(%(holidays)s::date[])
  GROUP BY 1, 2, 3
  HAVING count(*) >= %(min_observations)s
)
INSERT INTO crowd_now.place_hourly_baseline
  (place_id, dow, hour, avg_level, median_ppltn, p25_ppltn, p75_ppltn, sample_count, computed_at)
SELECT place_id, (extract(isodow FROM day)::int - 1)::smallint, hour,
       round(avg(level), 2),
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY ppltn))::integer,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY ppltn))::integer,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY ppltn))::integer,
       count(*), %(computed_at)s
FROM weekly
GROUP BY 1, 2, 3
"""


class BaselineRepository:
    def __init__(self, database: Database):
        self.database = database

    def recompute(self, now: datetime) -> int:
        """오늘(한국 날짜) 직전까지의 8주로 기준선을 통째로 다시 만든다."""
        end = datetime.combine(now.astimezone(KST).date(), time.min, tzinfo=KST)
        params = {
            "start": end - timedelta(weeks=WINDOW_WEEKS),
            "end": end,
            "holidays": sorted(KR_HOLIDAYS),
            "min_observations": MIN_OBSERVATIONS_PER_HOUR,
            "computed_at": now,
        }
        with self.database.connection() as connection, connection.transaction():
            connection.execute("DELETE FROM crowd_now.place_hourly_baseline")
            return max(0, connection.execute(_RECOMPUTE_SQL, params).rowcount)
