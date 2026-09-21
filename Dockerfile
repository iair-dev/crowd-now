# k3s 노드가 arm64입니다. 배포용은 linux/arm64로 빌드하세요.
# (infra/oracle/registry/README.md 참고. 로컬 검증은 네이티브 플랫폼으로 해도 됩니다.)

# 1단계 — React 화면 빌드
FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2단계 — Python 의존성. 클러스터 PostgreSQL을 쓰므로 psycopg가 포함됩니다.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS deps
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 3단계 — 런타임. api와 collector가 이 이미지를 공유하고 명령만 다릅니다.
FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Seoul
COPY --from=deps /app/.venv /app/.venv
COPY backend/ ./backend/
COPY --from=web /app/frontend/dist ./frontend/dist

# USER는 반드시 숫자로 둡니다. 이름으로 두면 쿠버네티스가 runAsNonRoot를 검증하지 못해
# "image has non-numeric user"로 컨테이너 생성이 거부됩니다.
RUN groupadd --gid 10001 crowd \
 && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin crowd
USER 10001:10001
EXPOSE 8000

# 127.0.0.1이 아니라 0.0.0.0에 바인딩해야 Service가 닿습니다.
# 프로세스 내 캐시가 파드마다 따로 놀지 않도록 워커는 1개입니다.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
