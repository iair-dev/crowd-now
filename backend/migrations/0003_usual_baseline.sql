SET search_path TO crowd_now, public;

-- 주별 대표값의 사분위. 주마다 값이 크게 갈리면 평소 비교를 보류한다.
-- sample_count는 유효한 주의 수다.
ALTER TABLE place_hourly_baseline
  ADD COLUMN p25_ppltn integer,
  ADD COLUMN p75_ppltn integer;
