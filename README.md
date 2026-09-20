# crowd-now (가칭) — 지금 어디 갈까

서울 주요 120개 장소의 **실시간 혼잡도**와 주변 정보(예측 인구, 날씨·대기질, 도로 소통, 주차장,
지하철·버스 도착, 따릉이, 문화행사)를 한 화면에서 비교·조회하는 웹 서비스입니다.
첫 지역은 서울(서울시 실시간 도시데이터)이고, 지역·데이터 소스를 플러그인 방식으로 늘려
**여러 지역의 혼잡도 정보를 다루는 플랫폼**으로 확장합니다.

> **현재 상태: 데이터 파이프라인 프로토타입.** 구현 계획 1-1~1-12(설정, 마이그레이션,
> 서울 Provider·매퍼, 예산 기반 Planner·Runner, 스냅샷 저장, Collector 루프, 보존 작업)를 구현했습니다.
> 샘플키 모드에서는 광화문·덕수궁 한 곳을 수집할 수 있습니다. 공식 엑셀 기반 120장소 시드와 웹 UI는
> 다음 단계입니다.
> 서비스명 `crowd-now`는 가칭이며 저장소명·이미지명·도메인(`crowd.iair.dev`)에만 쓰이므로
> 바꾸기 쉽습니다.

## 프로토타입 실행

Python 3.12와 [uv](https://docs.astral.sh/uv/)가 필요합니다. 인증키가 없으면 서울시 샘플키를
사용하며 광화문·덕수궁 한 곳만 조회합니다.

```bash
uv sync
uv run pytest -q
uv run ruff check .

# 실제 서울시 light/full 응답 조회 후 정규화 결과 확인
uv run python -m backend.cli fetch-once
uv run python -m backend.cli fetch-once --full

# PostgreSQL을 준비하고 .env의 DATABASE_URL을 설정한 뒤
uv run python -m backend.cli migrate
uv run python -m backend.cli seed-places --provider seoul

# 한 번 저장해 본 뒤 30초 주기 Collector 실행
uv run python -m backend.cli collect-once --kind light --limit 1
uv run python -m backend.collector

# DB에 기록된 최근 Collector 성공 확인(기본 허용 지연 120분)
uv run python -m backend.cli healthcheck

# 최소 API: /api/v1/health, /api/v1/config, /docs
uv run uvicorn backend.main:app --reload
```

`provider_quota`가 일 단위에서 시간 단위 스키마로 바뀌었습니다. 초기 프로토타입의 `0001_init`을 이미
적용한 로컬 DB는 저장할 데이터가 없을 때 `crowd_now` 스키마를 삭제한 뒤 마이그레이션을 다시 적용해야 합니다.

현재 `places.json`은 샘플키 검증용 장소 한 곳만 담은 프로토타입 시드입니다. 공식 120장소 엑셀에
좌표 열을 채운 뒤 아래 명령으로 전체 시드를 생성합니다.

```bash
uv run python scripts/seed-from-xlsx.py /path/to/seoul-places.xlsx
```

## 테스트

```bash
uv run pytest -q                      # 단위 테스트. DB 없이 동작
uv run ruff check .

# 저장 트랜잭션까지 실제 PostgreSQL로 검증하려면 빈 테스트 DB를 가리킵니다.
# 이 DB의 crowd_now 스키마는 매 실행마다 삭제·재생성되므로 개발용 DB를 넣지 마세요.
createdb crowd_now_test
TEST_DATABASE_URL=postgresql://USER:PASSWORD@127.0.0.1:5432/crowd_now_test uv run pytest -q
```

Collector는 같은 관측시각의 중복 스냅샷을 만들지 않고 최신 수집 확인 시각만 갱신합니다. 매일 04:30 KST에
최신값이 참조하지 않는 90일 이전 스냅샷, 60일 이전 행사, 30일 이전 실행 이력을 배치 삭제합니다.
HTTP 예외의 URL에 포함된 서울시 인증키는 저장·로그 전에 `***`로 마스킹됩니다.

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

## 기술 스택 (요약)

| 영역 | 선택 | 비고 |
| --- | --- | --- |
| 백엔드 | Python 3.12+, FastAPI, uvicorn, httpx, pydantic-settings, psycopg 3 | [toss-invest-monitor](../toss-invest-monitor) 와 같은 구성 |
| 수집기 | 같은 코드베이스의 별도 프로세스 (`python -m backend.collector`) | API와 분리해 독립 배포·재시작 |
| DB | PostgreSQL 18 (공용 인스턴스, 전용 스키마 `crowd_now`) | 로컬 `iair-postgres`, 운영 `postgres.database.svc` |
| 프론트엔드 | React 19, TypeScript, Vite 7, TanStack Query, react-router, Tailwind CSS 4, Recharts | 지도: Kakao Maps JS SDK (교체 가능하게 캡슐화) |
| 배포 | 단일 Docker 이미지(arm64) → OCIR → ArgoCD → k3s, `crowd.iair.dev` | [infra/oracle](../../infra/oracle/README.md) 패턴 그대로 |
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

- 로컬 인프라(PostgreSQL/MinIO, `iair-network`): [/workpsace/infra/README.md](../../infra/README.md)
- 운영 클러스터(k3s, ArgoCD, OCIR, Cloudflare Tunnel): [/workpsace/infra/oracle/README.md](../../infra/oracle/README.md)
