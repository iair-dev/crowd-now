from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.config import Settings
from backend.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    configure_logging(config.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = config
        yield

    app = FastAPI(
        title="crowd-now API",
        version="0.1.0",
        docs_url=None if config.public_host else "/docs",
        redoc_url=None,
        lifespan=lifespan,
    )

    @app.get("/api/v1/health", tags=["operation"])
    async def health():
        return {
            "status": "ok",
            "db": "not_checked",
            "providers": {"seoul_citydata": {"mode": "sample" if config.sample_mode else "configured"}},
            "version": "0.1.0-prototype",
        }

    @app.get("/api/v1/config", tags=["configuration"])
    async def runtime_config():
        return {
            "map": {"provider": "kakao", "app_key": config.kakao_map_app_key},
            "default_region": "seoul",
            "refresh_interval_seconds": 60,
            "features": {"sse": False, "baseline": False},
        }

    return app


app = create_app()
