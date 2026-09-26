# 07. 구현 계획

다음 세션부터 이 순서로 진행한다. 각 단계는 **완료 기준**을 만족해야 다음으로 넘어간다.
단계 안의 작업은 위에서 아래로가 자연스럽지만, 프론트(3단계)는 API 스키마가 고정되는 2단계 중반부터 병행할 수 있다.

## 0. 준비 (사용자가 직접 해야 하는 것)

| # | 작업 | 산출물 |
| --- | --- | --- |
| 0-1 | 서비스명 확정 (`crowd-now` 유지 여부) | 저장소·이미지·네임스페이스·도메인 이름 |
| 0-2 | 서울 열린데이터광장 회원가입 → 인증키 발급 | `SEOUL_OPENAPI_KEY` |
| 0-3 | ~~장소 목록 파일 다운로드~~ **완료.** `scripts/build-seed.py`가 자동으로 받는다 | `places.json` (121곳) |
| 0-4 | Kakao Developers 앱 생성, JavaScript 키, 플랫폼 도메인 등록 (`http://localhost:5173`, `https://crowd.iair.dev`) | `KAKAO_MAP_APP_KEY` |
| 0-5 | ~~GitHub 저장소 생성, Actions 시크릿 등록~~ **완료** | `git@github.com:iair-dev/crowd-now.git` |

0-2·0-3·0-4·0-5는 완료했다. 0-1(서비스명)은 `crowd-now`로 굳었다.

## 1. 데이터 파이프라인

1단계 완료. 공식 목록 기반 121장소 시드까지 반영했고(`scripts/build-seed.py`), 티어1 20곳
실수집으로 동작을 확인했다. 남은 것은 Collector 장기 실행 관찰뿐이다.

| # | 작업 | 메모 |
| --- | --- | --- |
| 1-1 | 스캐폴딩: `uv init`, `pyproject.toml`, `ruff.toml`, 루트 `package.json`, `.env.example`, `.gitignore`, `git init` | 05-project-structure.md 1·3·4장 |
| 1-2 | `backend/config.py`, `logging.py`, `db.py`(psycopg 풀, 트랜잭션, `search_path=crowd_now`) | |
| 1-3 | `migrations/0001_init.sql` + `cli migrate` (`schema_migrations` 기준 미적용 파일만 실행) | 03-data-model.md 3장 |
| 1-4 | `scripts/fetch-sample.sh`: 인증키로 `citydata`·`citydata_ppltn` 응답 2~3개 장소를 `fixtures/`에 저장 | **매핑 표 검증의 근거**. 샘플키 모드는 광화문·덕수궁만 |
| 1-5 | `providers/seoul/mapper.py` + `test_seoul_mapper.py` (픽스처 기반) | 필드 누락은 None. 03 문서 4장 매핑 표를 실제 응답에 맞게 수정 |
| 1-6 | `scripts/build-seed.py` → `places.json`, `cli seed-places` | 공식 엑셀(코드·이름)과 장소 목록 API(좌표)를 이름으로 병합 |
| 1-7 | `providers/seoul/client.py` (httpx, tenacity 백오프, `RESULT.CODE` 해석), `provider.py` | |
| 1-8 | `scheduling/planner.py` + `test_planner.py`: 티어 주기, 예산 잔량÷남은 시간, 만기 선택 | 국면 A 설정(20곳·30분) 기본 |
| 1-9 | `scheduling/runner.py` + `test_runner.py`(respx로 429/500/타임아웃): 순차 실행, 서킷, `collect_runs`, 시간별 quota 증가 | 실패한 장소의 다음 만기를 백오프 뒤로 이동. `Plan.deferred_count > 0`이 지속되면 설정 경고. 일일 한도 초과 코드는 KST 자정까지 중단 |
| 1-10 | `repositories/snapshots.py`: snapshot INSERT + latest UPSERT + forecasts 덮어쓰기 + events UPSERT를 한 트랜잭션으로 | 같은 `observed_at`이면 latest.collected_at만 갱신 |
| 1-11 | `backend/collector.py` 루프(30초 tick), `cli collect-once`, `cli healthcheck` | |
| 1-12 | `scheduling/jobs.py` retention (일 1회) | baseline은 v1 |

**완료 기준**
- `npm run migrate && npm run seed` 후 `places` 121행. (확인: 티어 1/2/3 = 20/82/19)
- `npm run dev:collector`를 30분 돌리면 티어1 20곳의 `place_latest`가 채워지고 최근 1시간
  `provider_quota.used` 합계가 40 이하.
- 매퍼 테스트가 픽스처 3종을 통과하고, 러너 테스트가 429 → 백오프 → 성공 시나리오를 통과.
- 인증키를 비우면 샘플키 모드로 광화문·덕수궁 1곳만 수집되며 오류 없이 돈다.

## 2. API

2-1~2-9 구현 완료. 120장소 합성 데이터에서 목록 p95 5.8ms, 상세 2.2ms로 측정했다.

| # | 작업 |
| --- | --- |
| 2-1 | `api/schemas.py` (04-api-spec.md 스키마), `api/errors.py` 오류 형식 |
| 2-2 | `GET /health`, `GET /config` |
| 2-3 | `GET /regions`, `GET /regions/{code}/places` (필터·정렬·ETag·max-age), `services/listing.py` |
| 2-4 | `GET /places/{id}` (`services/detail.py`: latest + full snapshot + forecasts + events), `GET /places/{id}/history` |
| 2-5 | `GET /regions/{code}/rankings` (3종; `rising`은 v1) |
| 2-6 | `POST /admin/collect` (Bearer), `PUBLIC_HOST` 있을 때 `/docs` 비활성 |
| 2-7 | `main.py`: 라우터 등록, `frontend/dist` 정적 서빙(없으면 API만), TrustedHost |
| 2-8 | `test_api.py`: 테스트 스키마에 시드+스냅샷 삽입 후 각 엔드포인트 검증, 304 동작 |
| 2-9 | `cli export-openapi` → `frontend/openapi.json`, `npm run gen:api` 타입 생성 |

**완료 기준**
- `/docs`에서 전 엔드포인트가 명세와 같은 스키마로 보인다.
- 목록 API를 두 번 부르면 두 번째가 304. 120곳 응답 p95 200ms 이하(로컬 측정).
- `unavailable` 장소가 정렬 뒤로 가고 `freshness.status`가 규칙대로 나온다.

## 3. 웹 MVP

3-1~3-10 구현 완료. Kakao 지도 키가 없으면 좌표 분포 화면으로 대체된다(`PlotMap`).
호스트에 Node.js가 없어 `scripts/node.sh`가 컨테이너로 npm을 실행한다.

| # | 작업 |
| --- | --- |
| 3-1 | Vite + React 19 + TS + Tailwind 4 스캐폴딩, `/api` 프록시, ESLint/Prettier, Vitest |
| 3-2 | `api/client.ts`, `api/queries.ts` (TanStack Query, refetchInterval 60초), `app/config.ts` |
| 3-3 | `lib/crowd.ts` 토큰, `lib/time.ts`, `components/` (CrowdPill, FreshnessBadge, Skeleton, EmptyState) |
| 3-4 | `features/map/MapCanvas.tsx` (Kakao SDK 로더, 120 마커, 색상, 선택 강조, 뷰포트 ↔ URL) |
| 3-5 | `features/places/` 목록·카드·필터 바·정렬, URL 상태 동기화 |
| 3-6 | `features/detail/` 상세 패널: 섹션 순서는 01 문서 7장. ForecastChart·HistoryChart는 lazy |
| 3-7 | `features/rankings/` 탭 3종 |
| 3-8 | 반응형: 모바일 지도/목록 토글 + 바텀시트, 데스크톱 2단 |
| 3-9 | About 페이지(출처·갱신 주기·면책), 하단 출처 표기 |
| 3-10 | 단위 테스트: crowd 토큰, url-state, 카드 렌더링 |

**완료 기준**
- 로컬에서 홈 → 마커 클릭 → 상세 → 랭킹 흐름이 동작하고 새로고침해도 URL로 상태가 복원된다.
- 지연 장소가 회색 + 배지로 보이고, 수집 대기 장소는 시드 정보만 보인다.
- 모바일 폭(390px)에서 가로 스크롤 없음. Lighthouse 접근성 90 이상.

## 4. 배포

4-1~4-7 완료(2026-09-21). https://crowd.iair.dev 에서 동작하며 수집기가 주요 20곳을 30분 주기로
갱신한다. 남은 것은 4-8(갤러리 등록)이다.
2026-09-26 도메인을 https://crowd.iair.app 으로 옮겼다. 예전 주소 crowd.iair.dev는 301로 넘어온다.

| # | 작업 |
| --- | --- |
| 4-1 | `Dockerfile`(3단계, arm64, UID 10001), `.dockerignore`, `compose.yaml`(api 8100, collector, iair-network) |
| 4-2 | `k8s/deployment-api.yaml`(Deployment+Service+Ingress), `k8s/deployment-collector.yaml`(Recreate, exec liveness) |
| 4-3 | `k8s/migration-job.yaml`(PreSync Job이 마이그레이션과 장소 시드를 함께 적용) |
| 4-4 | `scripts/seal-secret.sh` → `k8s/sealed-secret.yaml` (SEOUL_OPENAPI_KEY, ADMIN_SECRET, KAKAO_MAP_APP_KEY) |
| 4-5 | `postgres-credentials` 시크릿을 `crowd` 네임스페이스로 복사, `ocir-cred` 생성 (infra/oracle/registry 스크립트) |
| 4-6 | `.github/workflows/deploy.yml` (기존 템플릿, 태그 치환 대상 2파일), `argocd/application.yaml` 적용 |
| 4-7 | 첫 배포 확인: `https://crowd.iair.dev`, `/api/v1/health` ok, Loki에서 수집 로그 |
| 4-8 | **열린데이터광장 활용 갤러리 등록** (서비스 URL·인증키) → 한도 해제 확인 → `SEOUL_DAILY_QUOTA=0`, `SEOUL_ACTIVE_PLACE_LIMIT=0`, light 5/10/15분·full 10/30/60분으로 전환 |
| 4-9 | 배포 절차를 README에 기록 (기존 프로젝트 README 형식) |

**완료 기준**
- push → Actions → ArgoCD 동기화 → 새 이미지가 두 Deployment에 적용된다.
- 갤러리 등록 후 120곳 전체가 fresh 상태를 유지하고 `/health`의 quota가 한도 없이 증가한다.

## 5. v1

| # | 작업 |
| --- | --- |
| 5-1 | `place_hourly_baseline` 계산 잡(04:00 KST), `services/detail.py`에 `baseline.relative` |
| 5-2 | 상세 화면 "평소 대비" 표시, 랭킹 `rising` |
| 5-3 | SSE `GET /stream` (psycopg LISTEN) + 수집기 NOTIFY, 프론트 EventSource + 폴링 폴백 |
| 5-4 | 비교 화면 `/compare?ids=` |
| 5-5 | 즐겨찾기(localStorage), 공유 링크 정리 |
| 5-6 | 다크 모드 토큰, 접근성 점검, Playwright e2e(홈·상세·랭킹·모바일) |
| 5-7 | 티어 자동 승격·강등 (최근 24시간 상세 조회 수) |
| 5-8 | `LIVE_CMRCL_STTS` 상권 결제 수준 저장·표시 |

## 6. v2

| # | 작업 |
| --- | --- |
| 6-1 | 두 번째 Provider (1순위 인천공항): 02 문서 13장 절차로 추가하며 절차 문서를 검증·수정 |
| 6-2 | 지역 선택 UI, `capabilities` 기반 섹션 구성 |
| 6-3 | 영문 UI (서울 영문 API) |
| 6-4 | PWA, 알림은 별도 결정 |

## 세션 배분 (참고)

| 세션 | 범위 |
| --- | --- |
| 다음 세션 | 1-1 ~ 1-7 (스캐폴딩, 스키마, 픽스처, 매퍼, 시드, 클라이언트) |
| 그 다음 | 1-8 ~ 1-12, 2-1 ~ 2-4 |
| 그 다음 | 2-5 ~ 2-9, 3-1 ~ 3-5 |
| 그 다음 | 3-6 ~ 3-10 |
| 그 다음 | 4단계 전체 |

1단계 시작 전에 0-1(이름)과 0-2(인증키)가 있어야 한다. 인증키가 없으면 샘플키 모드로 1곳만 수집하면서
1-1 ~ 1-5까지는 진행할 수 있다.
