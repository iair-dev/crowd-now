SET search_path TO crowd_now, public;

-- 서울시 문화행사 정보. 진행 중이거나 예정된 행사만 주기적으로 통째로 바꿔 넣는다.
-- events.url의 cultcode로 연결해 요금·운영 시간·무료 여부를 보완한다.
CREATE TABLE culture_events (
  cultcode text PRIMARY KEY,
  title text NOT NULL,
  category text,
  district text,
  place text,
  target text,
  fee text,
  is_free boolean,
  hours text,
  period_text text,
  starts_on date,
  ends_on date,
  lat double precision,
  lng double precision,
  org_url text,
  image_url text,
  fetched_at timestamptz NOT NULL
);
