# 04. API 명세

기본 경로 `/api/v1`. 아래는 구현된 응답과 일치한다(2026-09-21 기준). 모든 응답은 `application/json; charset=utf-8`, snake_case, 시각은 `+09:00` ISO 8601.
읽기 API는 인증이 없다. FastAPI가 OpenAPI 문서를 자동 생성하며(`/docs`는 개발 환경에서만),
프론트 타입은 그 스키마에서 생성한다.

## 공통

### 오류 형식
```json
{ "error": { "code": "not_found", "message": "장소를 찾을 수 없습니다." } }
```
| HTTP | code | 상황 |
| --- | --- | --- |
| 400 | `invalid_parameter` | 잘못된 쿼리 값 |
| 401 | `unauthorized` | admin 경로에 Bearer 누락/불일치 |
| 404 | `not_found` | 지역·장소 없음 |
| 429 | `rate_limited` | (v1, Traefik 미들웨어) |
| 503 | `unavailable` | DB 연결 불가 |

### 캐시
- 목록·랭킹·상세: `ETag` + `Cache-Control: public, max-age=30`. `If-None-Match` 일치 시 `304`.
- ETag는 응답 본문에서 요청마다 달라지는 값(`generated_at`, `age_seconds`)을 뺀 뒤 해시한다.
  그대로 해시하면 데이터가 같아도 매번 새 ETag가 나와 304가 동작하지 않는다.
  신선도 단계(`status`)는 해시에 포함해 fresh에서 stale로 바뀌면 새 응답을 받게 한다.
- health, config, admin: `Cache-Control: no-store`.

### 신선도 객체 (여러 응답에 공통)
```json
{ "observed_at": "2026-09-20T14:05:00+09:00", "collected_at": "2026-09-20T14:06:12+09:00",
  "age_seconds": 187, "status": "fresh" }
```
`status`: `fresh | stale | unavailable` (판정 규칙은 02-architecture 5.3).

## 엔드포인트

### `GET /health`
운영 상태. 프로브와 사람이 함께 쓴다. `degraded`도 200.
```json
{
  "status": "ok",
  "db": "ok",
  "providers": {
    "seoul_citydata": {
      "last_success_at": "2026-09-20T14:06:12+09:00", "lag_seconds": 72,
      "quota": { "day": "2026-09-20", "used": 412, "limit": 1000 },
      "circuit": "closed"
    }
  },
  "version": "a1b2c3d"
}
```

### `GET /config`
프론트 런타임 설정. 이미지 재빌드 없이 키·기본 지역을 바꾸기 위해 존재한다.
```json
{ "map": { "provider": "kakao", "app_key": "..." }, "default_region": "seoul",
  "refresh_interval_seconds": 60, "features": { "sse": false, "baseline": false } }
```

### `GET /regions`
```json
{ "items": [ { "code": "seoul", "name": "서울", "name_en": "Seoul",
  "center": { "lat": 37.5665, "lng": 126.9780 }, "default_zoom": 11,
  "capabilities": ["crowd","forecast","traffic","parking","transit","bike","weather","air","events"],
  "attribution": "서울 열린데이터광장 · 서울시 실시간 도시데이터",
  "place_count": 120, "freshness": { "...": "지역 내 최신 관측 기준" } } ] }
```

### `GET /regions/{code}/places`
지도·목록의 단일 데이터 소스. 장소 + 최신 발췌.

| 쿼리 | 값 | 기본 |
| --- | --- | --- |
| `category` | `tourist_zone,park` (복수 콤마) | 전체 |
| `crowd_level` | `1,2` | 전체 |
| `sort` | `least_crowded` / `most_crowded` / `name` | `least_crowded` |
| `q` | 장소명 부분 일치 | |
| `forecast_at` | 현재 이후 12시간 이내의 ISO 8601 시각. 시간대 오프셋 포함 | 최근 관측 기준 |
| `compare` | 비교할 장소 ID. 쉼표로 연결해 최대 3개 | 미선택 |

`forecast_at`을 지정하면 혼잡도 필터와 정렬에 해당 시각의 예상을 사용한다. 예보가 없는 장소는 혼잡도 필터에서 제외하며, 필터가 없으면 마지막에 배치한다. `crowd`에는 항상 관측값을 담고 `forecast`에 예상 단계와 시각을 담는다. 기본 응답의 예상 시각은 지역의 첫 유효한 미래 예보다. 응답의 `forecast_times`는 장소 검색과 필터에 관계없이 지역에서 고를 수 있는 시각을 제공한다.

`summary`의 날씨·주차 등은 마지막 전체 수집에서 읽고 `detail_freshness`로 갱신 상태를 확인한다. `events_confirmed`는 행사 목록을 최근 전체 수집에서 확인했는지를 나타낸다.

`baseline`은 상세와 같은 평소 비교다. 아래 상세 설명을 따른다.

`comparison`은 지정한 장소를 입력 순서대로 반환한다. 장소 검색·카테고리·혼잡도 필터는 `items`에 적용한다. 비교 항목은 해당 장소의 관측과 동일한 요청 시각의 예보를 담는다.
```json
{
  "region": "seoul", "generated_at": "2026-09-20T14:07:00+09:00", "total": 120,
  "forecast_at": "2026-09-20T15:00:00+09:00",
  "forecast_times": ["2026-09-20T15:00:00+09:00"],
  "items": [
    { "id": 14, "external_code": "POI014", "name": "홍대 관광특구", "category": "tourist_zone",
      "lat": 37.5563, "lng": 126.9236, "tier": 1,
      "crowd": { "level": 3, "label": "약간 붐빔", "ppltn_min": 24000, "ppltn_max": 26000 },
      "forecast": { "at": "2026-09-20T15:00:00+09:00", "level": 4 },
      "summary": { "temp": 27.3, "sensible_temp": 29.1, "pm10_level": "좋음", "traffic_level": 2,
                   "parking_free": 118, "event_count": 2 },
      "freshness": { "observed_at": "...", "collected_at": "...", "age_seconds": 187, "status": "fresh" } }
  ]
}
```

### `GET /regions/{code}/events`

둘러보기의 행사 목록을 반환한다. `today`, `weekend_start`, `weekend_end`는 한국 날짜다. `starting_today`에는 오늘 시작하는 행사, `ending_this_weekend`에는 이번 토·일 중 오늘 이후 또는 당일에 끝나는 행사, `free_today`에는 오늘이 행사 기간에 포함되며 무료가 확인된 행사가 들어간다.

행사별 `external_key`와 `place_id`로 장소 상세에 연결할 수 있다. `place_name`은 혼잡도 관측 장소의 이름이고, `venue`는 행사장이다. 여러 장소가 같은 행사를 수집한 경우 한 목록에서 중복을 제거한다.

### `GET /places/{id}`
상세 화면 한 번 호출. `capabilities`에 없는 항목은 키 자체를 생략한다.
```json
{
  "place": { "id": 14, "region": "seoul", "external_code": "POI014", "name": "홍대 관광특구",
             "name_en": "Hongdae Special Tourist Zone", "category": "tourist_zone",
             "lat": 37.5563, "lng": 126.9236, "tier": 1 },
  "crowd": { "level": 3, "label": "약간 붐빔", "message": "사람이 몰려 있을 가능성이 크고 ...",
             "ppltn_min": 24000, "ppltn_max": 26000,
             "freshness": { "...": "" } },
  "demographics": { "male_rate": 41.2, "female_rate": 58.8,
                    "age_rates": { "0": 0.4, "10": 6.1, "20": 43.0, "30": 22.5, "40": 12.0, "50": 8.8, "60": 4.9, "70": 2.3 },
                    "resident_rate": 18.0, "non_resident_rate": 82.0, "replaced": false },
  "forecasts": [ { "at": "2026-09-20T15:00:00+09:00", "level": 3, "label": "약간 붐빔", "ppltn_min": 26000, "ppltn_max": 28000 } ],
  "baseline": { "avg_level": 2.6, "median_ppltn": 21000, "relative": "busier", "sample_count": 31 },
  "weather": { "temp": 27.3, "sensible_temp": 29.1, "humidity": 61, "precip_type": "없음", "precip_msg": "...",
               "uv_level": "높음", "sunset": "18:31", "observed_at": "...",
               "hourly": [ { "at": "2026-09-20T15:00:00+09:00", "temp": 28, "precip_chance": 10, "sky": "맑음" } ] },
  "air": { "pm10": 21, "pm10_level": "좋음", "pm25": 12, "pm25_level": "좋음", "index_label": "좋음" },
  "traffic": { "level": 2, "label": "서행", "avg_speed_kmh": 19.4, "message": "...", "observed_at": "..." },
  "detail_freshness": { "observed_at": "...", "age_seconds": 640, "status": "fresh" },
  "parking": { "realtime_count": 1, "total_capacity": 640, "total_occupied": 522,
               "lots": [ { "name": "홍대 공영주차장", "capacity": 220, "occupied": 201, "realtime": true,
                           "paid": true, "observed_at": "...", "lat": 0, "lng": 0 } ] },
  "transit": { "subway": [ { "station": "홍대입구", "line": "2호선",
                             "arrivals": [ { "route": "성수행", "direction": "내선", "message": "2분 후 도착" } ] } ],
               "bus": [ { "stop": "홍대입구역", "ars_id": "14015", "arrivals": [ { "route": "273", "message": "3분 후" } ] } ] },
  "bike": { "total_parked": 37, "stations": [ { "name": "홍대입구역 2번출구", "parked": 12, "racks": 20, "lat": 0, "lng": 0 } ] },
  "events": [ { "name": "홍대 버스킹 페스티벌", "period_text": "2026-09-19~2026-09-21", "starts_on": "2026-09-19",
                "ends_on": "2026-09-21", "venue": "걷고싶은거리", "is_free": true, "url": "https://...", "thumbnail_url": "https://...",
                "fee": null, "hours": "18:00 ~ 23:00", "category": "축제-문화/예술" } ],
  "attribution": "서울 열린데이터광장 · 서울시 실시간 도시데이터 · 서울시 문화행사 정보"
}
```
행사의 `fee`·`hours`·`category`는 서울시 문화행사 정보에서 원문 주소의 `cultcode`로 연결해 채운다. 연결되지 않으면 `null`이다. `is_free`는 도시데이터 값이 없을 때만 문화행사 정보로 보완한다. 둘러보기 행사(`/regions/{code}/events`)도 같은 필드를 갖는다.

`baseline`은 최근 관측을 같은 요일·시간대의 평소와 비교한다. `relative`는 `quieter | similar | busier`이고 `sample_count`는 유효한 주의 수다.

- 수집기가 매일 04:30 KST 이후 한 번 오늘 직전 8주로 `place_hourly_baseline`을 다시 만든다. 같은 관측 시각의 중복은 하나로 친다. 날짜·시간대마다 관측이 3건 이상이면 그 주의 대표값으로 중앙값을 쓴다. 공휴일은 빼고, 대표값들의 중앙값과 사분위를 저장한다.
- 유효한 주가 4개 미만이거나, 사분위 범위가 중앙값의 50%를 넘거나, 관측일이 공휴일이거나, 관측이 120분을 넘었으면 `null`이다.
- 추정 인구 범위의 위쪽이 평소의 80% 미만이면서 500명 이상 적으면 `quieter`, 아래쪽이 120%를 넘으면서 500명 이상 많으면 `busier`, 나머지는 `similar`다. 출처 범위가 계단처럼 끊겨 한 칸 차이가 정확히 80%가 되므로 경계는 포함하지 않는다. 화면은 `quieter`만 ‘평소보다 한산’으로 표시한다.

### `GET /places/{id}/history`
| 쿼리 | 값 | 기본 |
| --- | --- | --- |
| `hours` | 1~168 | 24 |
| `step` | `raw` / `hour` | `raw` (`hours` > 48이면 강제 `hour`) |
```json
{ "place_id": 14, "from_at": "...", "to_at": "...", "step": "raw",
  "points": [ { "at": "2026-09-19T14:05:00+09:00", "level": 2, "ppltn_min": 15000, "ppltn_max": 17000 } ] }
```

### `GET /regions/{code}/rankings`
| 쿼리 | 값 | 기본 |
| --- | --- | --- |
| `kind` | `least_crowded` / `most_crowded` / `with_events` / `rising` (v1) | 필수 |
| `category` | 콤마 복수 | 전체 |
| `limit` | 1~50 | 10 |

`fresh` 상태 장소만 대상으로 한다. `rising`은 1시간 전 스냅샷 대비 level 상승분으로 정렬.
```json
{ "kind": "least_crowded", "generated_at": "...",
  "items": [ { "rank": 1, "id": 77, "name": "서울숲공원", "category": "park",
               "crowd": { "level": 1, "label": "여유", "ppltn_min": 3000, "ppltn_max": 3500 },
               "event_count": 0, "freshness": { "...": "" } } ] }
```

### `GET /stream?region=seoul` (v1)
Server-Sent Events. 이벤트 종류:
```
event: snapshot
data: {"place_id":14,"level":3,"label":"약간 붐빔","observed_at":"..."}

event: heartbeat
data: {"at":"..."}
```
30초 heartbeat. 클라이언트 재접속 시 `Last-Event-ID`는 지원하지 않으며, 재접속 후 목록 API를 한 번 다시 부른다.

### `POST /admin/collect`
헤더 `Authorization: Bearer <ADMIN_SECRET>`. 예산을 소비하므로 응답에 사용량을 돌려준다.
```json
// 요청
{ "provider": "seoul_citydata", "kind": "full", "place_ids": [14, 77] }   // place_ids 생략 = 만기 장소 전체
// 응답 202
{ "run_id": 918, "requested": 2, "quota": { "used": 414, "limit": 1000 } }
```

### `POST /admin/baseline/recompute` (v1)
기준선 재계산을 즉시 실행. 응답 `202 { "run_id": 919 }`.

## Pydantic 스키마 이름 (backend/api/schemas.py)

`Freshness`, `CrowdState`, `PlaceSummary`, `PlaceListResponse`, `PlaceDetail`, `ForecastPoint`, `Baseline`,
`WeatherBlock`, `AirBlock`, `TrafficBlock`, `ParkingBlock`, `TransitBlock`, `BikeBlock`, `EventItem`,
`HistoryResponse`, `RankingResponse`, `RegionSummary`, `HealthResponse`, `ConfigResponse`, `CollectRequest`, `ErrorResponse`.
프론트 타입은 `npm run gen:api`(openapi-typescript)로 `frontend/src/api/schema.d.ts`에 생성한다.

## 구현 메모 (2026-09-21)

- `capabilities`에 없는 블록은 상세 응답에서 `null`로 나간다. 지역마다 제공 항목이 다르기 때문이다.
- 상세의 `detail_freshness`는 마지막 full 스냅샷의 신선도다. 혼잡도는 light로 자주 갱신되지만
  날씨·교통·주차는 full 수집 시각을 따르므로 화면에서 따로 표시한다.
- `history`는 `hours > 48`이면 `step`을 `hour`로 강제한다. 원본 그대로 주면 응답이 과도하게 커진다.
- 목록·랭킹·상세 p95는 120장소 기준 로컬에서 6ms 미만이다(측정: 2026-09-21).
- DB에 연결되지 않은 상태에서도 앱은 뜨고 `/health`가 `db: "down"`을 알린다. 데이터 엔드포인트는 503이다.
