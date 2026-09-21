# 03. 데이터 모델

## 1. 도메인 개념

| 개념 | 뜻 | 예 |
| --- | --- | --- |
| Region | 하나의 데이터 소스가 담당하는 지역 단위. Provider와 1:1 | 서울 (`seoul`, provider `seoul_citydata`) |
| Place | 혼잡도가 측정되는 장소. 지역 안에서 외부 코드로 식별 | `POI014 · 홍대 관광특구` |
| Snapshot (Observation) | 특정 관측 시각의 장소 상태. 혼잡도 + 부가 항목 | 2026-09-20 14:05 홍대 '약간 붐빔' 24,000~26,000명 |
| Latest | 장소별 가장 최근 스냅샷의 발췌(빠른 조회용) | |
| Forecast | 출처가 발표한 시간대별 예측 | 18:00 '붐빔' |
| Event | 장소 인근 문화행사 | 서울세계불꽃축제 |
| Baseline (v1) | 요일×시간대 평균 혼잡도. 자체 이력으로 계산 | 토 14시 평균 3.1 |

## 2. ERD

```mermaid
erDiagram
  regions ||--o{ places : "has"
  places ||--o{ place_snapshots : "records"
  places ||--o| place_latest : "latest"
  place_snapshots ||--o| place_latest : "points to"
  places ||--o{ place_forecasts : "forecasts"
  places ||--o{ events : "hosts"
  places ||--o{ place_hourly_baseline : "baseline"
```

`collect_runs`, `provider_quota`, `schema_migrations`는 운영용 테이블로 도메인 관계가 없다.

## 3. 스키마 (DDL, PostgreSQL 18)

전용 스키마 `crowd_now`를 쓴다. 공용 DB `iair`에 앱별 스키마를 두는 기존 방식(kbo는 `kbo_magic`)과 같다.
아래가 `backend/migrations/0001_init.sql`의 초안이다.

```sql
CREATE SCHEMA IF NOT EXISTS crowd_now;
SET search_path TO crowd_now;

CREATE TABLE schema_migrations (
  version     text PRIMARY KEY,                 -- '0001_init'
  applied_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE regions (
  code          text PRIMARY KEY,               -- 'seoul'
  name          text NOT NULL,                  -- '서울'
  name_en       text,
  provider      text NOT NULL,                  -- 'seoul_citydata'
  center_lat    double precision NOT NULL,
  center_lng    double precision NOT NULL,
  default_zoom  smallint NOT NULL DEFAULT 11,
  timezone      text NOT NULL DEFAULT 'Asia/Seoul',
  capabilities  jsonb NOT NULL DEFAULT '[]',    -- ["crowd","forecast","demographics","traffic","parking","transit","bike","weather","air","events","commercial"]
  attribution   text NOT NULL,                  -- 출처 표기 문구
  enabled       boolean NOT NULL DEFAULT true,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE places (
  id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  region_code    text NOT NULL REFERENCES regions(code),
  external_code  text NOT NULL,                 -- 'POI001'
  name           text NOT NULL,                 -- '강남 MICE 관광특구'
  name_en        text,
  category       text NOT NULL,                 -- tourist_zone | heritage | dense_area | commercial | park
  lat            double precision NOT NULL,
  lng            double precision NOT NULL,
  tier           smallint NOT NULL DEFAULT 2 CHECK (tier BETWEEN 1 AND 3),
  enabled        boolean NOT NULL DEFAULT true,
  next_light_at  timestamptz NOT NULL DEFAULT now(),   -- Planner가 갱신
  next_full_at   timestamptz NOT NULL DEFAULT now(),
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (region_code, external_code)
);
CREATE INDEX places_due_light ON places (enabled, next_light_at);
CREATE INDEX places_due_full  ON places (enabled, next_full_at);

CREATE TABLE place_snapshots (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  place_id       integer NOT NULL REFERENCES places(id),
  observed_at    timestamptz NOT NULL,          -- 출처 관측 시각 (PPLTN_TIME)
  collected_at   timestamptz NOT NULL DEFAULT now(),
  kind           text NOT NULL,                 -- 'light' | 'full'
  crowd_level    smallint CHECK (crowd_level BETWEEN 1 AND 4),
  crowd_label    text,                          -- 출처 원문 ('약간 붐빔')
  crowd_message  text,
  ppltn_min      integer,
  ppltn_max      integer,
  demographics   jsonb,   -- {male_rate, female_rate, age_rates:{"0":..,"10":..,...,"70":..}, resident_rate, non_resident_rate}
  traffic        jsonb,   -- {level:1..3, label, avg_speed_kmh, message, observed_at}
  weather        jsonb,   -- {temp, sensible_temp, max_temp, min_temp, humidity, wind_speed, precip_type, precip_msg, uv_level, uv_msg, sunrise, sunset, observed_at, hourly:[{at, temp, precip_chance, sky}]}
  air            jsonb,   -- {pm10, pm10_level, pm25, pm25_level, index_label, message}
  parking        jsonb,   -- {lots:[{code,name,capacity,occupied,observed_at,paid,lat,lng}], total_capacity, total_occupied}
  transit        jsonb,   -- {subway:[{station,line,arrivals:[{route,direction,message,seconds}]}], bus:[{stop,ars_id,arrivals:[{route,message}]}]}
  bike           jsonb,   -- {stations:[{id,name,parked,racks,lat,lng}], total_parked}
  commercial     jsonb,   -- {level, payment_count, payment_amount_min, payment_amount_max, categories:[...], observed_at}
  raw            jsonb,   -- 원본. 개발 환경에서만 채움, 운영은 NULL
  UNIQUE (place_id, observed_at, kind)
);
CREATE INDEX place_snapshots_place_time ON place_snapshots (place_id, observed_at DESC);
CREATE INDEX place_snapshots_collected  ON place_snapshots (collected_at);

CREATE TABLE place_latest (
  place_id       integer PRIMARY KEY REFERENCES places(id),
  snapshot_id    bigint NOT NULL REFERENCES place_snapshots(id),
  observed_at    timestamptz NOT NULL,
  collected_at   timestamptz NOT NULL,
  crowd_level    smallint,
  crowd_label    text,
  ppltn_min      integer,
  ppltn_max      integer,
  summary        jsonb NOT NULL DEFAULT '{}',   -- 목록 카드용 발췌 {temp, sensible_temp, pm10_level, traffic_level, parking_free, event_count}
  full_snapshot_id bigint REFERENCES place_snapshots(id),  -- 마지막 full 스냅샷 (light만 갱신됐을 때 상세 항목 참조용)
  updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE place_forecasts (
  place_id       integer NOT NULL REFERENCES places(id),
  forecast_at    timestamptz NOT NULL,
  crowd_level    smallint,
  crowd_label    text,
  ppltn_min      integer,
  ppltn_max      integer,
  issued_at      timestamptz NOT NULL,
  PRIMARY KEY (place_id, forecast_at)
);

CREATE TABLE events (
  id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  place_id       integer NOT NULL REFERENCES places(id),
  external_key   text NOT NULL,                 -- sha1(name|period_text|venue) 앞 16자
  name           text NOT NULL,
  period_text    text,
  starts_on      date,
  ends_on        date,
  venue          text,
  lat            double precision,
  lng            double precision,
  is_free        boolean,
  url            text,
  thumbnail_url  text,
  extra          jsonb,
  first_seen_at  timestamptz NOT NULL DEFAULT now(),
  last_seen_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (place_id, external_key)
);
CREATE INDEX events_place_seen ON events (place_id, last_seen_at DESC);

CREATE TABLE place_hourly_baseline (      -- v1
  place_id       integer NOT NULL REFERENCES places(id),
  dow            smallint NOT NULL CHECK (dow BETWEEN 0 AND 6),   -- 0=일 (KST)
  hour           smallint NOT NULL CHECK (hour BETWEEN 0 AND 23),
  avg_level      numeric(3,2),
  median_ppltn   integer,
  sample_count   integer NOT NULL,
  computed_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (place_id, dow, hour)
);

CREATE TABLE collect_runs (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider         text NOT NULL,
  kind             text NOT NULL,               -- 'light' | 'full' | 'manual' | 'baseline' | 'retention'
  started_at       timestamptz NOT NULL DEFAULT now(),
  finished_at      timestamptz,
  requested        integer NOT NULL DEFAULT 0,
  succeeded        integer NOT NULL DEFAULT 0,
  failed           integer NOT NULL DEFAULT 0,
  quota_used_today integer,
  error            text
);
CREATE INDEX collect_runs_provider_started ON collect_runs (provider, started_at DESC);

CREATE TABLE provider_quota (
  provider    text NOT NULL,
  hour_start  timestamptz NOT NULL,              -- UTC 정각. 일 합계는 KST 날짜 경계로 SUM
  used        integer NOT NULL DEFAULT 0,
  PRIMARY KEY (provider, hour_start)
);
```

설계 메모
- `place_snapshots`의 유일 키에 `kind`를 포함한 이유: 같은 관측 시각에 light와 full이 둘 다 들어올 수 있다.
  full은 light를 포함하므로 조회 시 full을 우선한다.
- `place_latest.full_snapshot_id`: light 수집으로 혼잡도만 갱신된 뒤에도 상세 화면이 마지막 full의
  날씨·주차·교통을 보여줄 수 있게 한다. 각 항목의 관측 시각은 jsonb 안에 함께 저장돼 개별로 "N분 전"을 표시한다.
- `raw`는 운영에서 NULL이다. 저장 용량과 개인정보 검토 부담을 줄이고, 디버깅은 픽스처와 로그로 한다.
- 파티셔닝은 하지 않는다. 90일 보존 기준 250만 행 수준이며, 삭제는 `collected_at` 인덱스로 일별 배치 처리한다.

## 4. 서울시 실시간 도시데이터 → 모델 매핑

> 필드명은 2026-09-20 샘플키의 실제 light/full 응답을
> `backend/providers/seoul/fixtures/`에 저장해 검증했다. 매퍼는 누락 필드를 `None`으로 처리한다.

### 4.1 인구·예측 (`citydata_ppltn`, `citydata`의 `LIVE_PPLTN_STTS`)

| 출처 필드 | 모델 | 변환 |
| --- | --- | --- |
| `AREA_NM`, `AREA_CD` | `places.name`, `places.external_code` | 시드와 대조. 불일치 시 경고 로그 |
| `PPLTN_TIME` | `observed_at` | `YYYY-MM-DD HH:MM` KST → timestamptz |
| `AREA_CONGEST_LVL` | `crowd_label`, `crowd_level` | 여유=1, 보통=2, 약간 붐빔=3, 붐빔=4 |
| `AREA_CONGEST_MSG` | `crowd_message` | |
| `AREA_PPLTN_MIN`, `AREA_PPLTN_MAX` | `ppltn_min`, `ppltn_max` | int |
| `MALE_PPLTN_RATE`, `FEMALE_PPLTN_RATE` | `demographics.male_rate`, `female_rate` | float |
| `PPLTN_RATE_0` … `PPLTN_RATE_70` | `demographics.age_rates` | `{"0":..,"10":..,...,"70":..}` |
| `RESNT_PPLTN_RATE`, `NON_RESNT_PPLTN_RATE` | `demographics.resident_rate`, `non_resident_rate` | |
| `REPLACE_YN` | `demographics.replaced` | 'Y'면 대체값(출처가 추정치로 채움) 표시 |
| `FCST_YN`, `FCST_PPLTN[]` | `place_forecasts` | `FCST_TIME` → `forecast_at`, `FCST_CONGEST_LVL` → level, `FCST_PPLTN_MIN/MAX`. `issued_at = observed_at` |

### 4.2 부가 항목 (`citydata` full 응답)

| 출처 블록 | 모델 컬럼 | 발췌 규칙 |
| --- | --- | --- |
| `ROAD_TRAFFIC_STTS.AVG_ROAD_DATA` (`ROAD_TRAFFIC_IDX`, `ROAD_TRAFFIC_SPD`, `ROAD_MSG`, `ROAD_TRAFFIC_TIME`) | `traffic` | 원활=1, 서행=2, 정체=3. 링크별 상세(`ROAD_TRAFFIC_STTS[]`)는 저장하지 않음(용량 대비 가치 낮음) |
| `PRK_STTS[]` (`PRK_NM`, `PRK_CD`, `CPCTY`, `CUR_PRK_CNT`, `CUR_PRK_TIME`, `CUR_PRK_YN`, `PAY_YN`, `LAT`, `LNG`, 요금 필드) | `parking` | 전체 목록을 저장하되 용량·점유 합계는 `CUR_PRK_YN=Y`인 실시간 제공 주차장만 계산. 실시간 제공 개수 포함 |
| `SUB_STTS[]` (`SUB_STN_NM`, `SUB_STN_LINE`, `SUB_STN_X/Y`, `SUB_DETAIL[]`: `SUB_ARMG1`, `SUB_ARVINFO`, `SUB_ROUTE_NM`, `SUB_DIR`, `SUB_ARVTIME`…) | `transit.subway` | 역 좌표(X=경도, Y=위도)와 도착 메시지 상위 4건 |
| `BUS_STN_STTS[]` (`BUS_STN_NM`, `BUS_ARS_ID`, `BUS_STN_X/Y`) | `transit.bus` | 정류소 좌표(X=경도, Y=위도). 샘플키 실응답 32곳에는 `BUS_DETAIL`이 없으므로 도착 상세는 실인증키로 재확인 |
| `SBIKE_STTS[]` (`SBIKE_SPOT_NM`, `SBIKE_SPOT_ID`, `SBIKE_PARKING_CNT`, `SBIKE_RACK_CNT`, `SBIKE_X`, `SBIKE_Y`) | `bike` | 대여소 목록 + 합계. X=경도, Y=위도 |
| `WEATHER_STTS[]` (`TEMP`, `SENSIBLE_TEMP`, `MAX_TEMP`, `MIN_TEMP`, `HUMIDITY`, `WIND_SPD`, `PRECPT_TYPE`, `PCP_MSG`, `UV_INDEX_LVL`, `UV_MSG`, `SUNRISE`, `SUNSET`, `WEATHER_TIME`, `FCST24HOURS[].RAIN_CHANCE`) | `weather` | 시간별 예보는 24건 유지 |
| `WEATHER_STTS[]` (`PM10`, `PM10_INDEX`, `PM25`, `PM25_INDEX`, `AIR_IDX`, `AIR_IDX_MAIN`, `AIR_MSG`) | `air` | 대기질은 날씨와 분리 저장 |
| `EVENT_STTS[]` (`EVENT_NM`, `EVENT_PERIOD`, `EVENT_PLACE`, `EVENT_X`, `EVENT_Y`, `PAY_YN`, `THUMBNAIL`, `URL`) | `events` | `EVENT_PERIOD` 파싱. `PAY_YN=N`은 무료, `Y`는 유료, 누락은 알 수 없음 |
| `CHARGER_STTS[]` | (MVP 미저장) | 전기차 충전소. 화면 요구가 생기면 `parking.chargers`로 |
| `LIVE_CMRCL_STTS` (`AREA_CMRCL_LVL`, `AREA_SH_PAYMENT_CNT`, `AREA_SH_PAYMENT_AMT_MIN/MAX`, `CMRCL_RSB[]`, `CMRCL_TIME`) | `commercial` | v1. 상권 결제 수준. `CMRCL_TIME` 형식은 `YYYYMMDD HHMM` |

### 4.3 장소 카테고리

| 서울시 분류 | `places.category` | 기본 티어 |
| --- | --- | --- |
| 관광특구 | `tourist_zone` | 1 |
| 고궁·문화유산 | `heritage` | 3 |
| 인구밀집지역 (주요 역) | `dense_area` | 2 (강남역·홍대입구역·잠실역 등 대형 역은 1) |
| 발달상권 | `commercial` | 2 (성수·압구정·연남 등 핫플은 1) |
| 공원 | `park` | 2 (한강공원 주요 지구는 1, 소규모는 3) |

## 5. 혼잡도 정규화

| level | 서울 라벨 | 의미 | 색 토큰 | 아이콘 |
| --- | --- | --- | --- | --- |
| 1 | 여유 | 여유롭게 이동 가능 | `--crowd-1` (녹색 계열) | ○ |
| 2 | 보통 | 사람이 있지만 불편하지 않음 | `--crowd-2` (노란 계열) | ◔ |
| 3 | 약간 붐빔 | 이동 시 불편 | `--crowd-3` (주황 계열) | ◑ |
| 4 | 붐빔 | 인파 밀집, 이동 어려움 | `--crowd-4` (빨간 계열) | ● |

다른 소스가 5단계나 수치를 주면 Provider 매퍼가 4단계로 접는다. 원문 라벨은 `crowd_label`에 그대로 남긴다.

## 6. 보존과 집계

| 대상 | 정책 | 실행 |
| --- | --- | --- |
| `place_snapshots` | 90일 지나면 삭제 | 수집기 일일 작업 04:30 KST, 1만 행 단위 배치 |
| `events` | `last_seen_at` 60일 지나면 삭제 | 같은 일일 작업 |
| `collect_runs` | 30일 | 같은 일일 작업 |
| `place_hourly_baseline` | 최근 8주 스냅샷으로 매일 04:00 재계산 (v1) | `sample_count < 4`인 셀은 UI에서 "데이터 부족" |
| `provider_quota` | 삭제 안 함 (행이 작음) | |

## 7. 시드 데이터 형식

`backend/providers/seoul/places.json` — `scripts/build-seed.py`가 두 공개 소스를 합쳐 만든다.
장소 코드·한글·영문 이름·분류는 데이터셋 첨부 엑셀("서울시 주요 121장소 목록.xlsx", 2026-04-14 기준 121곳),
좌표는 서울시 실시간 도시데이터 웹서비스의 장소 목록 API에서 받는다. 두 소스를 이름으로 맞추며
표기 차이(가운뎃점·괄호·공백)를 정규화한다. 런타임 지오코딩은 하지 않는다.

```json
{
  "region": {
    "code": "seoul", "name": "서울", "name_en": "Seoul",
    "center": {"lat": 37.5665, "lng": 126.9780}, "zoom": 11,
    "capabilities": ["crowd","forecast","demographics","traffic","parking","transit","bike","weather","air","events"],
    "attribution": "서울 열린데이터광장 · 서울시 실시간 도시데이터"
  },
  "places": [
    {"external_code": "POI001", "name": "강남 MICE 관광특구", "name_en": "Gangnam MICE Special Tourist Zone",
     "category": "tourist_zone", "lat": 37.5110, "lng": 127.0590, "tier": 1}
  ]
}
```

`python -m backend.cli seed-places --provider seoul`이 이 파일을 `regions`, `places`에 UPSERT한다.
장소가 추가·변경되면 `build-seed.py`를 다시 실행한 뒤 시드를 반영한다.
