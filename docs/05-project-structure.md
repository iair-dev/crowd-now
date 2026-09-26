# 05. 프로젝트 구조

[toss-invest-monitor](../../toss-invest-monitor)의 배치(`backend/` + `frontend/` + 루트 `pyproject.toml` /
`package.json`, 단일 Dockerfile)를 따르고, 규모가 커지는 만큼 `backend/` 안을 계층별 패키지로 나눈다.

## 1. 디렉터리

```
crowd-now/
├── README.md
├── docs/                              # 이 설계 문서 세트
├── pyproject.toml                     # uv. fastapi, uvicorn, httpx, pydantic-settings, psycopg[binary], tenacity
├── uv.lock
├── package.json                       # 루트 오케스트레이션 스크립트 (아래 3장)
├── .env.example
├── .python-version                    # 3.12
├── Dockerfile                         # node 빌드 → uv deps → python slim 런타임 (arm64)
├── .dockerignore
├── compose.yaml                       # 로컬: api + collector, iair-network의 iair-postgres 사용
├── ruff.toml
│
├── backend/
│   ├── __init__.py
│   ├── main.py                        # create_app(): 라우터 등록, 정적 파일(frontend/dist) 서빙, 미들웨어
│   ├── config.py                      # Settings (pydantic-settings, .env)
│   ├── logging.py                     # JSON 한 줄 로거
│   ├── cli.py                         # migrate · seed-places · collect-once · healthcheck · baseline · retention
│   ├── collector.py                   # 수집기 엔트리포인트: python -m backend.collector
│   ├── db.py                          # psycopg 커넥션 풀, 트랜잭션 헬퍼, LISTEN/NOTIFY 유틸
│   ├── migrations/
│   │   └── 0001_init.sql              # 03-data-model.md 의 DDL
│   ├── domain/
│   │   ├── models.py                  # PlaceObservation, Forecast, EventItem, PlaceSeed, RegionSeed
│   │   ├── crowd.py                   # 4단계 정규화, 신선도 판정 함수
│   │   └── time.py                    # KST 파싱/직렬화
│   ├── providers/
│   │   ├── base.py                    # Provider Protocol
│   │   ├── registry.py                # code → Provider 인스턴스
│   │   └── seoul/
│   │       ├── client.py              # httpx 호출, URL 조립, 재시도(tenacity)
│   │       ├── mapper.py              # citydata JSON → PlaceObservation
│   │       ├── provider.py            # SeoulCitydataProvider
│   │       ├── places.json            # 시드 (121장소)
│   │       └── fixtures/              # 실제 응답 샘플 (테스트·매퍼 검증)
│   ├── scheduling/
│   │   ├── planner.py                 # 만기 장소 선택, 예산 계산, 티어 주기
│   │   ├── runner.py                  # 순차 실행, 백오프, 서킷, collect_runs 기록
│   │   └── jobs.py                    # 일일 작업: retention, baseline(v1)
│   ├── repositories/
│   │   ├── regions.py
│   │   ├── places.py
│   │   ├── snapshots.py               # insert snapshot + upsert latest (한 트랜잭션)
│   │   ├── forecasts.py
│   │   ├── events.py
│   │   ├── baseline.py
│   │   └── ops.py                     # collect_runs, provider_quota, schema_migrations
│   ├── services/
│   │   ├── listing.py                 # 목록 필터·정렬, ETag 계산
│   │   ├── detail.py                  # 상세 조립 (latest + full snapshot + forecasts + events + baseline)
│   │   ├── rankings.py
│   │   └── health.py
│   ├── api/
│   │   ├── deps.py                    # DB 세션, admin 인증, ETag 헬퍼
│   │   ├── schemas.py                 # Pydantic 응답 모델 (04-api-spec.md)
│   │   ├── errors.py                  # 오류 형식 변환
│   │   └── routers/
│   │       ├── health.py  config.py  regions.py  places.py  rankings.py  stream.py  admin.py
│   └── tests/
│       ├── conftest.py                # 테스트 DB(스키마 crowd_now_test) 준비, 픽스처 로더
│       ├── test_seoul_mapper.py       # 픽스처 → PlaceObservation 검증
│       ├── test_planner.py            # 예산·티어·만기 계산
│       ├── test_runner.py             # respx로 429/5xx 시나리오
│       ├── test_repositories.py
│       └── test_api.py                # TestClient
│
├── frontend/
│   ├── package.json  vite.config.ts  tsconfig.json  index.html  playwright.config.ts
│   ├── public/
│   ├── src/
│   │   ├── main.tsx                   # QueryClientProvider, RouterProvider, 테마
│   │   ├── app/
│   │   │   ├── router.tsx             # / , /places/:id , /rankings , /compare , /about
│   │   │   ├── layout/                # AppShell, Header, BottomSheet
│   │   │   └── config.ts              # /api/v1/config 로더
│   │   ├── api/
│   │   │   ├── schema.d.ts            # openapi-typescript 생성물 (커밋)
│   │   │   ├── client.ts              # fetch 래퍼, ETag, 오류 변환
│   │   │   └── queries.ts             # useRegions, usePlaces, usePlace, useHistory, useRankings
│   │   ├── features/
│   │   │   ├── map/                   # MapCanvas.tsx (Kakao 구현 캡슐화), markers.ts
│   │   │   ├── places/                # PlaceList, PlaceCard, FilterBar, SortMenu
│   │   │   ├── detail/                # PlaceDetail, ForecastChart(lazy), WeatherCard, TransitCard, ParkingCard, EventList, HistoryChart
│   │   │   ├── rankings/              # RankingTabs, RankingList
│   │   │   └── compare/               # (v1)
│   │   ├── components/                # Badge, FreshnessBadge, CrowdPill, Skeleton, EmptyState
│   │   ├── lib/
│   │   │   ├── crowd.ts               # 4단계 색·라벨·아이콘 토큰
│   │   │   ├── time.ts                # "5분 전" 포맷
│   │   │   └── url-state.ts           # 필터·선택·뷰포트 ↔ URL 파라미터
│   │   └── styles/                    # tailwind.css, tokens.css(라이트/다크 변수)
│   └── tests/                         # Playwright e2e (v1)
│
├── k8s/
│   ├── deployment-api.yaml            # Deployment + Service + Ingress (crowd.iair.app)
│   ├── deployment-collector.yaml      # Deployment (Recreate)
│   ├── migration-job.yaml             # ConfigMap(migrations) + PreSync Job
│   └── sealed-secret.yaml             # SEOUL_OPENAPI_KEY, ADMIN_SECRET, KAKAO_MAP_APP_KEY
├── argocd/application.yaml            # namespace crowd, path k8s
├── scripts/
│   ├── seal-secret.sh                 # 기존 프로젝트 스크립트 복사
│   ├── fetch-sample.sh                # 인증키로 샘플 응답을 fixtures/에 저장
│   ├── build-seed.py                  # 공식 목록 + 좌표 API → places.json
│   └── node.sh                        # Node.js 없는 호스트에서 npm 실행
└── .github/workflows/deploy.yml       # arm64 빌드 → OCIR → k8s/*.yaml 태그 치환
```

## 2. 모듈 의존 방향

```
api/routers → services → repositories → db
collector → scheduling → providers, repositories → db
providers → domain (외부 라이브러리는 httpx만)
domain 은 아무것도 import 하지 않음
```
`services`는 `providers`를 모르고, `providers`는 DB를 모른다. 이 두 규칙이 Provider 추가와 API 변경을 서로 독립시킨다.

## 3. 루트 package.json 스크립트

```json
{
  "scripts": {
    "dev:api":       "uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload",
    "dev:collector": "uv run python -m backend.collector",
    "dev:web":       "npm --prefix frontend run dev",
    "build":         "npm --prefix frontend run build",
    "start":         "uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000",
    "migrate":       "uv run python -m backend.cli migrate",
    "seed":          "uv run python -m backend.cli seed-places --provider seoul",
    "collect:once":  "uv run python -m backend.cli collect-once --kind full --limit 3",
    "gen:api":       "uv run python -m backend.cli export-openapi > frontend/openapi.json && npm --prefix frontend run gen:api",
    "test":          "uv run pytest -q",
    "test:web":      "npm --prefix frontend run test",
    "test:e2e":      "npm --prefix frontend exec -- playwright test --config frontend/playwright.config.ts",
    "lint":          "uv run ruff check . && npm --prefix frontend run lint",
    "format":        "uv run ruff format . && npm --prefix frontend run format"
  }
}
```

## 4. 환경변수 (`.env.example`)

```dotenv
# 필수
DATABASE_URL=postgresql://USER:PASSWORD@127.0.0.1:5432/iair     # 로컬 iair-postgres. 스키마 crowd_now는 마이그레이션이 만듦
SEOUL_OPENAPI_KEY=                                              # 서울 열린데이터광장 인증키. 비우면 샘플키 모드(광화문·덕수궁 1곳만)

# 수집 예산·주기
SEOUL_DAILY_QUOTA=1000            # 갤러리 등록 후 0(무제한)으로
SEOUL_ACTIVE_PLACE_LIMIT=20       # 티어·이름 순 상위 N곳만 수집. 갤러리 등록 후 0(전체)으로
SEOUL_RATE_LIMIT_PER_SEC=1
SEOUL_LIGHT_INTERVAL_MIN=30,30,30 # 티어1,2,3 (분). 갤러리 등록 후 5,10,15 로
SEOUL_FULL_INTERVAL_MIN=0,0,0     # 0 = full 수집 안 함(국면 A). 갤러리 등록 후 10,30,60 으로
SNAPSHOT_RETENTION_DAYS=90
STORE_RAW=false                   # 개발에서만 true

# API
ADMIN_SECRET=                     # /api/v1/admin/* Bearer. 비우면 admin 경로 비활성
PUBLIC_HOST=                      # 운영: crowd.iair.app. 비우면 로컬 모드(/docs 활성)
KAKAO_MAP_APP_KEY=                # /api/v1/config 로 프론트에 전달
LOG_LEVEL=INFO
TZ=Asia/Seoul
```

## 5. 툴링

| 영역 | 도구 | 설정 |
| --- | --- | --- |
| Python 의존성 | uv, `requires-python >= 3.12`, Docker는 3.13-slim | `pyproject.toml` |
| 린트/포맷 | ruff (E, F, I, B, UP; line-length 110) | `ruff.toml` |
| 테스트 | pytest, pytest-asyncio, respx(httpx 모킹) | `testpaths = ["backend/tests"]`, 테스트 스키마 `crowd_now_test` |
| 프론트 | Vite 7, React 19, TypeScript strict, Tailwind CSS 4, TanStack Query 5, react-router 7, Recharts, react-kakao-maps-sdk | `frontend/` |
| 타입 생성 | openapi-typescript | `npm run gen:api`, 생성물은 커밋 |
| 프론트 테스트 | Vitest + Testing Library(단위), Playwright(e2e, v1) | |
| 컨테이너 | Dockerfile 3단계, 비루트 UID 10001, `--workers 1` | toss-invest-monitor 와 동일 골격 |

## 6. 개발 워크플로

```bash
# 최초 1회
cd /workpsace/infra && make up                      # iair-postgres 기동
cd /workpsace/app/crowd-now
cp .env.example .env                                # DATABASE_URL, SEOUL_OPENAPI_KEY 채움
uv sync && npm --prefix frontend install
npm run migrate && npm run seed

# 평소 (터미널 3개)
npm run dev:api          # http://127.0.0.1:8000 (/docs 활성)
npm run dev:collector    # 수집 로그 확인
npm run dev:web          # http://127.0.0.1:5173, /api → 8000 프록시

# 확인
npm run collect:once     # 예산 3회 써서 즉시 수집
npm test && npm run lint
```

Docker로 한 번에 띄우기: `docker compose up -d --build` (api 8000 → 127.0.0.1:8100, collector, `iair-network`).

## 7. 코드 컨벤션

- 주석·문서·커밋 메시지는 한국어. 기존 두 프로젝트와 같다. 식별자는 영어.
- 시간은 항상 aware datetime. DB는 UTC, 화면은 KST. 변환은 `domain/time.py` 한 곳.
- 외부 응답 파싱은 `mapper.py`에서만. 다른 모듈은 `PlaceObservation`만 본다.
- SQL은 `repositories/`에만. 문자열 포맷으로 SQL을 만들지 않고 psycopg 파라미터를 쓴다.
- 새 마이그레이션은 `NNNN_설명.sql` 순번 파일. 적용 기록은 `schema_migrations`. 되돌리기 파일은 두지 않는다(전진만).
- 프론트 컴포넌트는 `features/<도메인>/` 아래에 두고, 두 feature 이상에서 쓰면 `components/`로 올린다.
