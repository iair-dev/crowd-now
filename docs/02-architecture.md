# 02. 시스템 아키텍처

## 1. 전체 구성

```mermaid
flowchart LR
  subgraph ext["외부 데이터"]
    SEOUL["서울 열린데이터광장<br/>citydata · citydata_ppltn"]
    NEXT["다음 지역 소스<br/>v2 예: 인천공항"]
  end

  subgraph k3s["k3s production · namespace crowd"]
    COL["collector<br/>python -m backend.collector<br/>스케줄러 + Provider 어댑터"]
    API["api<br/>uvicorn backend.main:app<br/>REST · SSE · 정적 파일"]
    PG[("PostgreSQL 18<br/>schema crowd_now")]
    COL -->|"INSERT snapshots<br/>UPSERT latest · forecasts · events"| PG
    PG -->|"SELECT latest, history"| API
    PG -.->|"NOTIFY crowd_now_updates (v1)"| API
  end

  SEOUL -->|"HTTPS JSON, 1 장소/호출"| COL
  NEXT -.-> COL

  BROWSER["브라우저<br/>React SPA"] -->|"/api/v1/*"| API
  API -->|"index.html, assets"| BROWSER
  BROWSER -->|"타일 · SDK"| KAKAO["Kakao Maps"]

  CF["Cloudflare Tunnel → Traefik Ingress<br/>crowd.iair.app"] --> API
```

- **api**와 **collector**는 같은 Docker 이미지, 다른 명령으로 뜬다. 코드·설정·마이그레이션을 한 곳에서 관리한다.
- 프론트엔드 빌드 결과물은 FastAPI가 정적 파일로 서빙한다(toss-invest-monitor와 동일). 개발 중에는
  Vite 개발 서버가 `/api`를 프록시한다.
- 지도 타일과 SDK는 브라우저가 Kakao에서 직접 받는다. 서버는 지도 키를 `/api/v1/config`로 넘겨주기만 한다.

## 2. 구성 요소

| 구성 요소 | 책임 | 위치 |
| --- | --- | --- |
| Provider 어댑터 | 외부 API 호출과 **정규화**. 지역/소스마다 하나. `list_places()`, `fetch_light()`, `fetch_full()` | `backend/providers/<name>/` |
| Planner | 장소별 다음 수집 시각과 종류(light/full)를 티어·예산에 따라 결정 | `backend/scheduling/planner.py` |
| Runner | Planner가 고른 작업을 순차(초당 1회) 실행. 재시도·백오프, 결과 적재, `collect_runs` 기록 | `backend/scheduling/runner.py` |
| Repository | SQL 접근 계층. latest / snapshot / forecast / event / baseline / quota | `backend/repositories/` |
| Services | 랭킹 계산, 신선도 판정, 기준선(평소 대비) 계산 | `backend/services/` |
| API 라우터 | 요청 검증, 응답 스키마, 캐시 헤더 | `backend/api/` |
| Web | 지도·목록·상세·랭킹 화면 | `frontend/src/` |

## 3. 데이터 흐름

```mermaid
sequenceDiagram
  participant P as Planner
  participant R as Runner
  participant S as Seoul API
  participant DB as PostgreSQL
  participant A as api
  participant B as 브라우저

  loop 매 30초
    P->>DB: 오늘 예산 잔량 조회, next_light_at / next_full_at <= now 인 장소 선택
    P-->>R: 작업 목록 [(place, kind)]
    loop 작업마다, 초당 1회
      R->>S: GET citydata_ppltn 또는 citydata (AREA_CD)
      S-->>R: JSON
      R->>R: Provider.mapper → PlaceObservation
      R->>DB: INSERT place_snapshots (같은 observed_at이면 건너뜀)
      R->>DB: UPSERT place_latest, place_forecasts, events
      R->>DB: UPDATE places.next_light_at / next_full_at, provider_quota.used += 1
    end
    R->>DB: INSERT collect_runs
    R->>DB: NOTIFY crowd_now_updates (v1)
  end

  B->>A: GET /api/v1/regions/seoul/places (If-None-Match)
  A->>DB: SELECT places JOIN place_latest
  A-->>B: 200 JSON + ETag 또는 304
  Note over B: 60초마다 반복 (MVP) → SSE 수신 (v1)
```

핵심 규칙
- `observed_at`(출처 관측 시각)을 스냅샷의 유일 키로 써서, 출처가 값을 갱신하지 않았으면 **같은 값을 두 번
  저장하지 않는다**. 이력의 밀도가 출처 갱신 주기를 그대로 반영한다.
- 수집 실패 시 `place_latest`를 지우지 않는다. 신선도는 조회 시점에 `now - observed_at`으로 판정한다.
- 모든 시각은 `timestamptz`(UTC 저장), API 응답은 `+09:00` ISO 8601.

## 4. Provider 추상화

```python
# backend/providers/base.py (개념 스케치)
class PlaceSeed(TypedDict):
    external_code: str
    name: str
    name_en: str | None
    category: str
    lat: float
    lng: float
    tier: int


@dataclass
class Forecast:
    forecast_at: datetime
    crowd_level: int | None
    crowd_label: str | None
    ppltn_min: int | None
    ppltn_max: int | None


@dataclass
class EventItem:
    external_key: str
    name: str
    period_text: str | None
    starts_on: date | None
    ends_on: date | None
    venue: str | None
    lat: float | None
    lng: float | None
    is_free: bool | None
    url: str | None
    thumbnail_url: str | None
    extra: dict | None


@dataclass
class PlaceObservation:
    observed_at: datetime
    crowd_level: int | None  # 1..4 정규화
    crowd_label: str | None  # 출처 원문 라벨
    crowd_message: str | None
    ppltn_min: int | None
    ppltn_max: int | None
    demographics: dict | None
    traffic: dict | None
    weather: dict | None
    air: dict | None
    parking: dict | None
    transit: dict | None
    bike: dict | None
    commercial: dict | None
    forecasts: list[Forecast]
    events: list[EventItem]
    raw: dict | None


class Provider(Protocol):
    code: str  # 'seoul_citydata'
    region: RegionSeed  # code, name, center, zoom, capabilities, attribution
    light_interval: dict[int, timedelta]  # 티어별 light 주기
    full_interval: dict[int, timedelta]  # 티어별 full 주기

    async def list_places(self) -> list[PlaceSeed]: ...
    async def fetch_light(self, place) -> PlaceObservation: ...  # 인구 + 예측만
    async def fetch_full(self, place) -> PlaceObservation: ...  # 전체 항목
```

- `light`/`full` 구분은 서울처럼 가벼운 엔드포인트가 따로 있는 소스를 위한 것이다. 없는 소스는 두 메서드가
  같은 호출을 한다.
- 정규화 실패(필드 누락)는 예외가 아니라 `None`으로 처리한다. 출처 스키마가 조금 바뀌어도 수집이 멈추지 않는다.
- `capabilities`(제공 항목 목록)를 지역에 저장해 프론트가 섹션을 조건부로 그린다. 인천공항처럼 혼잡도·예측만
  있는 소스도 같은 화면 틀을 쓴다.

## 5. 수집 전략

### 5.1 호출 예산 (가장 중요한 제약)

서울 열린데이터광장 인증키의 **기본 일일 트래픽은 1,000회**이고, 실시간 도시데이터는 **한 번에 1개 장소**만
조회된다. 공식 안내에 따르면 활용사례(갤러리)에 인증키와 함께 콘텐츠를 등록하면 제약 없이 계속 사용할 수 있다.
따라서 두 국면을 모두 설계에 넣는다.

| 국면 | 예산 | 정책 |
| --- | --- | --- |
| A. 개발·초기 배포 | 1,000/일 | `SEOUL_ACTIVE_PLACE_LIMIT=20`으로 티어 순 상위 20곳만 light 30분 주기 = 960/일. 나머지 100곳은 시드 정보만 표시("수집 대기") |
| B. 갤러리 등록 후 | 사실상 무제한(예절: 초당 1회) | 아래 티어 표 |

| 티어 | 장소 수(예) | light(인구+예측) | full(전체) | 중복 제거 후 일 호출 |
| --- | --- | --- | --- | --- |
| 1 | 30 (관광특구, 주요 상권, 한강·여의도 등) | 5분 | 10분 | 30×288 = 8,640 |
| 2 | 50 | 10분 | 30분 | 50×144 = 7,200 |
| 3 | 40 (고궁, 소규모 공원 등) | 15분 | 60분 | 40×96 = 3,840 |
| 합계 | 120 | | | 약 19,680/일, 평균 0.23 req/s |

full이 만기인 시각에는 별도 light 호출을 하지 않는다. full 응답이 인구·예측을 포함하므로 위 호출량은
두 주기의 합이 아니라 호출 시각의 합집합이다.

- 예산은 `provider_quota(provider, hour_start)`에 UTC 시간 버킷으로 기록한다. KST 오늘 사용량은 합산하고,
  `used_this_hour`는 현재 UTC 정각 버킷 한 행만 읽어 Planner에 전달한다. 현재+직전 버킷 합산은 수집 주기를
  과도하게 늦추므로 사용하지 않는다. Planner는 **남은 예산 ÷ 남은 시간**으로 시간당 허용치를 계산해
  그 안에서만 작업을 뽑는다. 예산이 부족하면 티어가 낮은 장소부터 주기를 늘린다.
- 설정값: `SEOUL_DAILY_QUOTA`(기본 1000), `SEOUL_ACTIVE_PLACE_LIMIT`(기본 20, 0이면 전체), `SEOUL_RATE_LIMIT_PER_SEC`(기본 1),
  티어별 주기. 갤러리 등록이 끝나면 환경변수만 바꿔 국면 B로 전환한다.
- 티어는 시드 파일의 초기값으로 시작하고, v1에서 "최근 24시간 상세 조회 수"로 자동 승격·강등한다.

### 5.2 실행 규칙
- 동시성 1, 호출 간 최소 간격 1초(+지터). 429/5xx는 지수 백오프(2, 4, 8분, 최대 30분), 연속 10회 실패 시
  해당 Provider 서킷 오픈 15분.
- 같은 관측 시각(`PPLTN_TIME`)이 이미 있으면 스냅샷은 건너뛰고 `place_latest.collected_at`만 갱신한다.
- full 성공은 인구 데이터도 포함하므로 `next_light_at = 완료 시각 + light 주기`와
  `next_full_at = 완료 시각 + full 주기`를 각각 갱신한다. light 성공은 `next_light_at`만 갱신한다.
- 수집기는 단일 인스턴스로만 뜬다(k8s `strategy: Recreate`, 로컬도 1개). 중복 폴링은 예산 낭비이자
  약관 위반 소지가 있다.
- 매 회차 결과를 `collect_runs`에 남기고, 5회 연속 실패 시 ERROR 로그(Loki에서 알림 연동 가능).

### 5.3 신선도 판정

| 상태 | 조건 | UI |
| --- | --- | --- |
| fresh | `now - observed_at` ≤ 2 × 해당 티어 light 주기 | 정상 색 |
| stale | 그 이상 ~ 120분 | 회색 + "N분 전" 배지 |
| unavailable | 120분 초과 또는 latest 없음 | "수집 대기 / 지연" 표시, 정렬 시 맨 뒤 |

## 6. 저장과 조회

- **place_latest**: 장소당 1행. 목록·지도·랭킹은 이 테이블과 `places`의 조인 한 번으로 끝난다.
- **place_snapshots**: 이력. `(place_id, observed_at DESC)` 인덱스. 24시간 추이와 기준선 계산의 원천.
  상세 항목은 jsonb로 두어 소스마다 다른 구조를 흡수한다.
- **place_forecasts**: 발표 시각마다 덮어쓴다. 예측은 이력 보존 대상이 아니다.
- **events**: 출처가 매번 전체 목록을 주므로 `(place_id, external_key)`로 UPSERT하고 `last_seen_at`을 갱신한다.
  24시간 이상 보이지 않으면 종료로 간주한다.
- **place_hourly_baseline** (v1): 최근 8주 스냅샷을 요일×시간으로 집계. 매일 04:00 KST에 수집기가 재계산.
- 보존: 스냅샷 90일(이후 삭제, 기준선은 별도 유지). `raw` 컬럼은 개발 환경에서만 채운다.
  90일 × 19,680건 ≈ 177만 행, jsonb 포함 수 GB 이내로 20GB PVC에 충분하다. 월별 파티셔닝은 필요해질 때 도입한다.

## 7. API 계층

- 경로 접두어 `/api/v1`. 응답은 snake_case JSON, 시각은 `+09:00` ISO 8601.
- 목록·랭킹 응답에 `ETag`(latest의 `max(updated_at)` 해시)와 `Cache-Control: public, max-age=30`.
  브라우저 폴링이 변경 없을 때 304로 끝난다.
- 프로세스 내 10초 캐시(목록·랭킹). 파드가 1개이므로 캐시 불일치가 없다. 파드를 늘릴 때 Redis를 검토한다.
- 오류 형식 `{"error": {"code": "not_found", "message": "..."}}`. 상세는 [04-api-spec.md](04-api-spec.md).
- OpenAPI 스키마를 `frontend/src/api/schema.d.ts`로 생성해 프론트 타입과 맞춘다.

## 8. 실시간 전달

| 단계 | 방식 | 이유 |
| --- | --- | --- |
| MVP | 브라우저가 60초마다 목록 API 재요청 (ETag) | 구현 비용이 거의 없고, 5분 주기 데이터에 60초는 충분 |
| v1 | `GET /api/v1/stream?region=seoul` SSE. 수집기가 적재 후 `NOTIFY crowd_now_updates` → api가 `LISTEN`하고 연결된 클라이언트에 `snapshot` 이벤트 push | Redis 없이 PostgreSQL만으로 단일 노드 pub/sub. 단방향이라 SSE로 충분 |

SSE는 30초 heartbeat, 클라이언트는 끊기면 지수 백오프 재접속 후 목록 즉시 재조회. Cloudflare Tunnel과 Traefik은
SSE를 통과시키지만 유휴 타임아웃(약 100초)이 있어 heartbeat가 필수다.

## 9. 프론트엔드 아키텍처

- **SPA (Vite + React 19 + TypeScript)**. 라우팅 react-router, 서버 상태 TanStack Query(`staleTime` 30초,
  `refetchInterval` 60초). UI 상태(선택 장소·필터·지도 뷰포트)는 URL 검색 파라미터에 둔다. 공유 링크가 상태를 복원한다.
- **지도 캡슐화**: `features/map/MapCanvas.tsx`가 `{places, selectedId, onSelect, viewport}`만 받는다.
  Kakao SDK 의존은 이 컴포넌트 안에만 있고, MapLibre 구현으로 교체해도 상위 코드는 바뀌지 않는다.
- **디자인 토큰**: 혼잡도 4단계 색·라벨·아이콘을 `lib/crowd.ts` 한 곳에서 정의. 라이트/다크는 CSS 변수.
- **성능**: 초기 번들에는 지도 로더와 목록만. 상세 패널의 차트(Recharts)는 lazy. 120개 마커는 SDK 기본 마커로 충분.
- **에러·빈 상태**: 수집 대기 장소, 지연 데이터, API 실패 시 마지막 성공 응답 유지(TanStack Query 기본 동작).

## 10. 배포

기존 두 앱과 같은 파이프라인을 쓴다. 차이는 Deployment가 두 개라는 점이다.

| 리소스 | 내용 |
| --- | --- |
| 이미지 | `icn.ocir.io/cnllupo1f1x2/crowd-now:<sha>` (arm64, GitHub Actions `ubuntu-24.04-arm`) |
| `Deployment/crowd-now-api` | replicas 1, RollingUpdate(maxUnavailable 0). 명령 `uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1`. requests 50m/128Mi, limits 500m/512Mi. readiness/liveness `/api/v1/health` |
| `Deployment/crowd-now-collector` | replicas 1, **Recreate**. 명령 `python -m backend.collector`. requests 50m/128Mi, limits 300m/256Mi. liveness는 `python -m backend.cli healthcheck` exec 프로브(최근 성공 수집 시각 검사) |
| `Service` / `Ingress` | 80 → 8000, host `crowd.iair.app`, ingressClass traefik. 인증서는 와일드카드가 자동 적용 |
| `Job/crowd-now-migrate` (PreSync) | ConfigMap의 `backend/migrations/*.sql`을 psql로 적용. 적용 여부는 `crowd_now.schema_migrations` 테이블로 판단(마이그레이션이 늘어나므로 버전 테이블 사용) |
| Secrets | `postgres-credentials`(database 네임스페이스에서 복사), `ocir-cred`, `crowd-now`(SealedSecret: `SEOUL_OPENAPI_KEY`, `ADMIN_SECRET`, `KAKAO_MAP_APP_KEY`) |
| 로컬 | `compose.yaml`: api + collector, `iair-network`의 `iair-postgres` 사용. 또는 `npm run dev:api` / `dev:collector` / `dev:web` |

Actions의 "bump image tag" 단계는 `k8s/deployment-api.yaml`과 `k8s/deployment-collector.yaml` 두 파일을 함께 치환한다.

## 11. 운영·관측

- 로그: 구조화 JSON 한 줄(로거 `backend`), stdout → Alloy → Loki. 수집 회차마다
  `provider, kind, requested, succeeded, failed, quota_used, duration_ms`.
- `/api/v1/health`: DB 연결, Provider별 마지막 성공 시각·지연 초·오늘 예산 사용량, 상태 `ok | degraded | down`.
  degraded도 200으로 응답한다. 파드 재시작으로 해결되지 않는 외부 문제이기 때문이다.
- Grafana(기존)에서 Loki 쿼리로 실패율 패널을 만든다. Prometheus 메트릭은 필요해질 때 추가.
- 수동 조작: `POST /api/v1/admin/collect`(Bearer `ADMIN_SECRET`)로 특정 장소·전체 즉시 수집.
  kbo-magic-number의 CronJob + curl 패턴으로 백업 트리거를 둘 수도 있다.

## 12. 보안

- 공개 읽기 전용 API. 인증 없음. 쓰기 경로는 `/api/v1/admin/*`만이며 Bearer 시크릿으로 보호. `/docs`는 운영에서 비활성.
- 컨테이너 비루트(UID 10001), 루트 파일시스템 읽기 전용, capabilities drop ALL (기존 매니페스트와 동일).
- 서울시 인증키·카카오 키는 SealedSecret. 카카오 JS 키는 브라우저에 노출되는 값이므로 카카오 콘솔의
  **도메인 제한**이 실제 보호 수단이다.
- 요청 폭주 대비 Traefik RateLimit 미들웨어(분당 300/IP)는 배포 후 트래픽을 보고 붙인다.

## 13. 새 지역/소스 추가 절차 (v2에서 검증)

1. `backend/providers/<name>/`에 `client.py`(호출), `mapper.py`(정규화), `places.json`(시드) 작성. `Provider` 프로토콜 구현.
2. `backend/providers/registry.py`에 등록. 지역 `capabilities`와 `attribution` 정의.
3. 응답 샘플을 `fixtures/`에 저장하고 매퍼 테스트 추가.
4. `python -m backend.cli seed-places --provider <name>`로 시드 적재.
5. 환경변수(키, 예산, 주기) 추가. 프론트는 `capabilities`에 따라 섹션을 자동으로 켠다. 지도 초기 뷰포트는 `regions.center / zoom`.
