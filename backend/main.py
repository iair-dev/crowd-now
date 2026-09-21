"""FastAPI 앱. API와 빌드된 React 화면을 함께 서빙한다."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.api.errors import ApiError, body, handle_api_error, handle_unexpected
from backend.api.routers import admin, meta, places, regions
from backend.config import ROOT, Settings
from backend.db import from_settings
from backend.logging import configure_logging
from backend.providers.seoul.metro import MetroClient

DIST = ROOT / "frontend" / "dist"
API_PREFIX = "/api/v1"
logger = logging.getLogger("backend.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    configure_logging(config.log_level)
    public_host = (
        config.public_host.strip().removeprefix("https://").removeprefix("http://").strip("/")
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        open_database(app)
        try:
            yield
        finally:
            await app.state.metro.close()
            if getattr(app.state, "database", None) is not None:
                app.state.database.close()
                app.state.database = None

    app = FastAPI(
        title="crowd-now API",
        version="0.1.0",
        docs_url=None if public_host else "/docs",
        redoc_url=None,
        openapi_url=None if public_host else "/openapi.json",
        lifespan=lifespan,
    )
    # lifespan 밖에서도 설정을 읽을 수 있어야 한다. ASGI 테스트 전송은 lifespan을 돌리지 않는다.
    app.state.settings = config
    app.state.database = None
    # 도착 정보만 조회 시점에 받아 온다. 키가 없으면 enabled가 False라 저장된 값을 쓴다.
    app.state.metro = MetroClient(
        config.metro_api_key,
        ttl_seconds=config.seoul_metro_cache_seconds,
        daily_budget=config.seoul_metro_daily_budget,
        timezone=config.tz,
    )
    if public_host:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=[public_host])

    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(Exception, handle_unexpected)

    for router in (meta.router, regions.router, places.router, admin.router):
        app.include_router(router, prefix=API_PREFIX)

    @app.exception_handler(404)
    async def missing(request: Request, _):
        if request.url.path.startswith(API_PREFIX):
            return JSONResponse(status_code=404, content=body("not_found", "경로를 찾을 수 없습니다."))
        return _spa_response()

    _mount_frontend(app)
    return app


def open_database(app: FastAPI):
    """DB 연결을 연다. 실패해도 앱은 뜨고 데이터 엔드포인트만 503을 돌려준다."""
    config = app.state.settings
    if getattr(app.state, "database", None) is not None or not config.database_dsn:
        return app.state.database
    try:
        database = from_settings(config)
        database.open()
        app.state.database = database
    except Exception:
        logger.exception("데이터베이스 연결에 실패했습니다")
        app.state.database = None
    return app.state.database


def _spa_response():
    index = DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    return JSONResponse(
        status_code=404,
        content=body("not_found", "화면 빌드가 없습니다. npm run build를 실행하세요."),
    )


def _mount_frontend(app: FastAPI) -> None:
    """빌드 결과가 있으면 정적 파일과 SPA 라우팅을 함께 제공한다."""
    assets = DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    async def index():
        return _spa_response()

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        # 없는 API 경로까지 화면 HTML을 돌려주면 클라이언트가 JSON 파싱에서 실패한다.
        if f"/{path}".startswith(API_PREFIX):
            return JSONResponse(status_code=404, content=body("not_found", "경로를 찾을 수 없습니다."))
        candidate = (DIST / path).resolve()
        if path and DIST.exists() and candidate.is_file() and candidate.is_relative_to(DIST.resolve()):
            return FileResponse(candidate)
        return _spa_response()


app = create_app()


def frontend_dist() -> Path:
    return DIST
