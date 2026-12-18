# crowd-now (가칭) — 지금 어디 갈까

서울 주요 121개 장소의 **실시간 혼잡도**와 주변 정보(예측 인구, 날씨·대기질, 도로 소통, 주차장,
지하철·버스 도착, 따릉이, 문화행사)를 한 화면에서 비교·조회하는 웹 서비스입니다.
첫 지역은 서울(서울시 실시간 도시데이터)이고, 지역·데이터 소스를 플러그인 방식으로 늘려
**여러 지역의 혼잡도 정보를 다루는 플랫폼**으로 확장합니다.

> **현재 상태: 배포 완료.** https://crowd.iair.app 에서 동작합니다.
> 121장소 전체를 티어별 5·10·15분 주기로 갱신합니다.
> 서비스명 `crowd-now`는 가칭이며 저장소명·이미지명·도메인(`crowd.iair.app`)에만 쓰이므로
> 바꾸기 쉽습니다.

## 실행

Python 3.12와 [uv](https://docs.astral.sh/uv/), Node.js 22가 필요합니다.
Node.js가 없는 환경에서는 `./scripts/node.sh npm ...`이 컨테이너로 대신 실행합니다.

```bash
cp .env.example .env          # DATABASE_URL과 SEOUL_OPENAPI_KEY를 채웁니다
uv sync
uv run python -m backend.cli migrate
uv run python -m backend.cli seed-places --provider seoul

# 화면 빌드
npm --prefix frontend install
npm --prefix frontend run build

# API + 화면을 한 프로세스로 띄웁니다
uv run uvicorn backend.main:app --port 8000
```

`http://127.0.0.1:8000`에서 화면이 열립니다. API 문서는 `/docs`입니다.

수집은 별도 프로세스입니다.

```bash
uv run python -m backend.cli collect-once --kind full --limit 1   # 한 번만
uv run python -m backend.collector                                # 30초 주기 루프
uv run python -m backend.cli healthcheck                          # 최근 성공 확인
uv run python -m backend.cli forecast-report --days 14             # 예보와 최근 관측 유지의 단계 일치율 비교
```

### 화면 개발

터미널 두 개로 나눠 씁니다. Vite 개발 서버가 `/api`를 FastAPI로 넘깁니다.

```bash
uv run uvicorn backend.main:app --port 8000 --reload
npm --prefix frontend run dev
```

인증키가 없으면 서울시 샘플키로 광화문·덕수궁 한 곳만 조회됩니다.
Kakao 지도 키(`KAKAO_MAP_APP_KEY`)가 없으면 지도 대신 좌표 분포로 표시하며, 나머지 기능은 그대로 동작합니다.

### 장소 시드

121장소 시드는 두 공개 소스를 합쳐 만듭니다. 목록이 바뀌면 다시 실행하세요.

```bash
uv run --with openpyxl python scripts/build-seed.py    # places.json 재생성
uv run python -m backend.cli seed-places --provider seoul
```

- 코드·한글·영문 이름·분류: 데이터셋 `OA-21778` 첨부 "서울시 주요 121장소 목록.xlsx"
- 장소 중심 좌표: 서울시 실시간 도시데이터 웹서비스의 장소 목록 API

두 소스를 이름으로 맞추므로 표기가 바뀌면 어떤 장소인지 알리고 실패합니다.
일일 한도가 풀리기 전에는 티어1 20곳만 수집하고 나머지는 "수집 대기"로 표시됩니다.

## 테스트

```bash
uv run pytest -q                      # 백엔드 단위 테스트. DB 없이 동작
uv run ruff check .
npm --prefix frontend run test        # 화면 단위·렌더링 테스트
npm --prefix frontend run lint

# 저장 트랜잭션까지 실제 PostgreSQL로 검증하려면 빈 테스트 DB를 가리킵니다.
# 이 DB의 crowd_now 스키마는 매 실행마다 삭제·재생성되므로 개발용 DB를 넣지 마세요.
createdb crowd_now_test
TEST_DATABASE_URL=postgresql://USER:PASSWORD@127.0.0.1:5432/crowd_now_test uv run pytest -q
```

Collector는 같은 관측시각의 중복 스냅샷을 만들지 않고 최신 수집 확인 시각만 갱신합니다. 매일 04:30 KST에
최신값이 참조하지 않는 90일 이전 스냅샷, 60일 이전 행사, 30일 이전 실행 이력을 배치 삭제합니다.
정확도 검증을 위한 혼잡도 예보 이력은 21일간 보관합니다.
HTTP 예외의 URL에 포함된 서울시 인증키는 저장·로그 전에 `***`로 마스킹됩니다.

## k3s 배포 (production)

GitHub Actions가 arm64 이미지를 빌드해 OCIR에 올리고, ArgoCD가 `k8s/`를 동기화합니다.
인프라 구성은 [iair-dev/infra](https://github.com/iair-dev/infra)를 보세요. ArgoCD Application도 그 저장소의 `cluster/apps/services/crowd-now.yaml`에 있습니다.

| 항목 | 값 |
| --- | --- |
| URL | https://crowd.iair.app (예전 주소 crowd.iair.dev는 301로 넘어옵니다) |
| 네임스페이스 | `crowd` |
| 이미지 | `icn.ocir.io/cnllupo1f1x2/crowd-now` |
| DB | `postgres.database.svc.cluster.local:5432` (클러스터 내부 전용) |
| 파드 | `crowd-now-api`(RollingUpdate), `crowd-now-collector`(Recreate) |

수집기는 **반드시 1개만** 떠야 합니다. 겹쳐 돌면 같은 장소를 두 번 호출해 일일 예산을 두 배로 씁니다.

Kakao 지도는 Kakao Developers 앱의 **Web 플랫폼에 등록된 사이트 도메인**에서만 뜹니다
(`https://crowd.iair.app`, `http://localhost:5173`). 등록되지 않은 도메인에서는 SDK 로드가 막혀
좌표 분포 화면으로 폴백합니다. 도메인을 바꾸면 여기부터 등록하세요.

### 최초 1회 준비

```bash
export KUBECONFIG=~/.kube/config-production

# 1. 네임스페이스·이미지 풀 시크릿·DB 자격증명 — infra 저장소에 SealedSecret으로 커밋
#    cluster/namespaces/crowd/ (infra 저장소 docs/registry.md "새 앱 배포하기")

# 2. 앱 시크릿 봉인 (서울 인증키, Kakao 키, 관리 토큰)
./scripts/seal-secret.sh

# 3. GitHub 저장소를 만들고 Actions 시크릿 OCIR_USERNAME / OCIR_TOKEN 등록
#    infra 저장소의 scripts/sync-github-secrets.sh crowd-now

# 4. ArgoCD에 등록 — infra 저장소 cluster/apps/services/crowd-now.yaml 을 커밋하면 root 앱이 만든다
```

장소 시드는 PreSync 마이그레이션 Job이 함께 넣으므로 따로 실행할 필요가 없습니다.

### 배포 흐름

`main`에 push하면 Actions가 테스트(실제 PostgreSQL 포함) → arm64 빌드 → OCIR 푸시 →
매니페스트 태그 갱신 커밋을 하고, ArgoCD가 그 커밋을 감지해 동기화합니다.
동기화 전에 PreSync 훅으로 `crowd-now-migrate` Job이 돌아 미적용 마이그레이션만 반영합니다.

### 호출 한도와 수집 주기

**일 1,000회 제한은 '실시간 지하철 오픈API'에만 걸립니다.** 열린데이터광장 인증키 안내의
원문은 이렇습니다.

> 오픈API를 통해서 1회 호출시 최대 1,000건만 요청이 가능하며, 1,000건이 넘는 경우 횟수를
> 나누어 호출하시면 됩니다.**(호출 횟수 제한은 없습니다.)**
> 실시간 지하철 오픈API는 1일 1,000회만 호출이 가능합니다.(인증키 1개당)

1,000은 **1회 호출당 최대 행 수**이지 하루 호출 횟수가 아닙니다. 우리가 쓰는 실시간 도시데이터는
일반 오픈API라 호출 횟수 제한이 없고, 따라서 **활용사례(갤러리) 등록도 필요하지 않습니다.**
갤러리 등록이 한도를 푸는 것은 실시간 지하철 오픈API 한정이며, 이 서비스는 그 API를 쓰지 않습니다
(지하철 도착 정보는 `citydata` 응답의 `SUB_STTS`에 함께 들어옵니다).

운영값은 `k8s/deployment-collector.yaml`의 `env`에 있습니다(시크릿이 아니므로 봉인하지 않습니다).

```
SEOUL_DAILY_QUOTA=0            # 무제한
SEOUL_ACTIVE_PLACE_LIMIT=0     # 121곳 전체
SEOUL_LIGHT_INTERVAL_MIN=5,10,15
SEOUL_FULL_INTERVAL_MIN=10,30,60
```

약 19,400회/일, 평균 0.22 req/s입니다.

#### light와 full을 나누는 이유

호출 수에 제한이 없으므로 비용은 **응답 크기**입니다. `citydata_ppltn`(light)은 수 KB지만
`citydata`(full)는 도로 링크와 정류소 상세 때문에 장소당 수백 KB에 이릅니다. 그래서 5분마다
바뀌는 인구는 light로 자주 받고, 날씨·주차·행사처럼 느리게 바뀌는 값은 full로 드물게 받습니다.
위 설정이면 full은 약 7,300회/일이라 하루 2GB 남짓입니다.

full 응답은 light 응답을 포함하므로, full을 수집하면 light 주기도 함께 미뤄집니다
(`next_due_times`의 `covers_light`). 호출 수가 제약이던 시절에는 두 주기를 같게 두어
매 수집을 full로 돌리는 편이 유리했지만, 지금은 그럴 이유가 없습니다.

#### 예산 로직을 남겨 둔 이유

`SEOUL_DAILY_QUOTA`를 0으로 두면 Planner의 시간당 배분이 꺼집니다. 로직 자체는 남겨 둡니다.
출처가 정책을 바꾸거나 다른 지역 Provider가 한도 있는 API를 쓸 때 값만 채우면 되고,
Runner는 `ERROR-337`(일별 트래픽 제한 초과)을 받으면 남은 작업을 KST 자정까지 미루므로
한도가 실제로 존재하더라도 스스로 멈춥니다.

### 로컬에서 운영과 같은 이미지 띄우기

```bash
docker compose up -d --build     # api(8100) + collector
docker compose logs -f collector
```


## 문서

| 문서 | 내용 |
| --- | --- |
| [01-product-plan.md](docs/01-product-plan.md) | 기획서: 배경, 목표, 사용자, 기능 범위(MVP/v1/v2), 화면 구성, 비기능 요구사항, 지표, 리스크, 로드맵 |
| [02-architecture.md](docs/02-architecture.md) | 시스템 아키텍처: 구성도, 데이터 흐름, 수집 전략(호출 한도), 실시간 전달, 배포·운영 |
| [03-data-model.md](docs/03-data-model.md) | 도메인 모델, DB 스키마, 서울 API 응답 필드 매핑, 보존 정책 |
| [04-api-spec.md](docs/04-api-spec.md) | 백엔드 REST/SSE API 명세 |
| [05-project-structure.md](docs/05-project-structure.md) | 저장소·모듈 구조, 툴링, 환경변수, 개발 워크플로 |
| [06-data-sources.md](docs/06-data-sources.md) | 서울시 실시간 도시데이터 상세, 확장 후보 데이터 소스 평가 |
| [07-implementation-plan.md](docs/07-implementation-plan.md) | 다음 세션부터 진행할 단계별 구현 계획과 완료 기준 |
| [10-product-decision.md](docs/10-product-decision.md) | 서울 서비스 개편 최종안 · 도착 시각별 비교, 행사 탐색, 출시 범위와 검증 기준 |

## 기술 스택 (요약)

| 영역 | 선택 | 비고 |
| --- | --- | --- |
| 백엔드 | Python 3.12+, FastAPI, uvicorn, httpx, pydantic-settings, psycopg 3 | [toss-invest-monitor](../toss-invest-monitor) 와 같은 구성 |
| 수집기 | 같은 코드베이스의 별도 프로세스 (`python -m backend.collector`) | API와 분리해 독립 배포·재시작 |
| DB | PostgreSQL 18 (공용 인스턴스, 전용 스키마 `crowd_now`) | 로컬 `iair-postgres`, 운영 `postgres.database.svc` |
| 프론트엔드 | React 19, TypeScript, Vite 7, TanStack Query, react-router, Tailwind CSS 4, Recharts | 지도: Kakao Maps JS SDK (교체 가능하게 캡슐화) |
| 배포 | 단일 Docker 이미지(arm64) → OCIR → ArgoCD → k3s, `crowd.iair.app` | [iair-dev/infra](https://github.com/iair-dev/infra) 패턴 그대로 |
| 테스트 | pytest(+respx 픽스처), Vitest, Playwright | |

## 주요 결정 사항

| 결정 | 이유 | 대안(보류) |
| --- | --- | --- |
| 지역/소스를 **Provider 어댑터**로 추상화하고 정규화된 도메인 모델에 저장 | "여러 지역 플랫폼"이 목표라 첫날부터 서울 전용 스키마를 피함 | 서울 응답을 그대로 저장 |
| 수집기를 API와 **별도 프로세스**로 분리 | 폴링 스케줄·호출 한도 관리를 API 트래픽과 독립시키고, 2개 이상 지역 수집 시 확장 용이 | API 프로세스 안 asyncio 루프 (toss 패턴) |
| **호출 예산(quota) 기반 적응형 폴링** | 서울 열린데이터광장 인증키 기본 한도가 하루 1,000회. 활용 갤러리 등록 전에는 이 한도 안에서 동작해야 함 | 고정 주기 폴링 |
| 최신값은 `place_latest` 테이블에서 읽고, 이력은 `place_snapshots`에 시계열 적재 | 목록·지도 API를 단순 조회로 p95 200ms 이하 유지 | 매번 스냅샷 집계 |
| 실시간 전달은 MVP에서 **클라이언트 60초 폴링 + ETag**, v1에서 SSE(PostgreSQL LISTEN/NOTIFY) | Redis 없이 단일 노드에서 충분. 초기 복잡도 최소화 | WebSocket, Redis pub/sub |
| 지도 SDK 키 등 런타임 설정은 `/api/config`로 전달 | 이미지 재빌드 없이 키 교체, 환경별 동일 이미지 | Vite 빌드 시 주입 |
| 마이그레이션은 번호 붙인 SQL 파일 + psql PreSync Job | [kbo-magic-number](../kbo-magic-number) 의 검증된 패턴 재사용 | Alembic |

## 관련 문서

- 로컬 인프라(PostgreSQL/MinIO, `iair-network`): [infra/local](https://github.com/iair-dev/infra/blob/main/local/README.md) (`/workspace/infra/local`)
- 운영 클러스터(k3s, ArgoCD, OCIR, Cloudflare Tunnel): [docs/production.md](https://github.com/iair-dev/infra/blob/main/docs/production.md)
