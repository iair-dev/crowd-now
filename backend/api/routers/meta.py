"""운영·설정 엔드포인트."""

from datetime import UTC

from fastapi import APIRouter, Request
from fastapi.responses import Response

from backend.api.deps import database_of, no_store, now, settings_of
from backend.api.schemas import (
    ConfigResponse,
    FeatureFlags,
    HealthResponse,
    MapConfig,
    ProviderHealth,
)
from backend.repositories.ops import OpsRepository

router = APIRouter(tags=["operation"])
VERSION = "0.1.0"
PROVIDER = "seoul_citydata"


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> Response:
    settings = settings_of(request)
    moment = now()
    db_status = "ok"
    last_success = None
    used_today = None
    try:
        database = database_of(request)
        operations = OpsRepository(database)
        last_success = operations.last_success_at(PROVIDER)
        quota = operations.quota_state(
            PROVIDER, moment, timezone=settings.tz, limit=settings.seoul_daily_quota
        )
        used_today = quota.used_today
    except Exception:
        db_status = "down"
    lag = (
        int((moment - last_success.astimezone(UTC)).total_seconds()) if last_success else None
    )
    # 수집 지연은 외부 요인이라 파드를 재시작해도 낫지 않는다. degraded로만 알린다.
    status = "down" if db_status == "down" else ("degraded" if lag is None or lag > 3600 else "ok")
    return no_store(
        HealthResponse(
            status=status,
            db=db_status,
            providers={
                PROVIDER: ProviderHealth(
                    mode="sample" if settings.sample_mode else "configured",
                    last_success_at=last_success,
                    lag_seconds=lag,
                    quota={
                        "used_today": used_today,
                        "limit": settings.seoul_daily_quota or None,
                    },
                )
            },
            version=VERSION,
        )
    )


@router.get("/config", response_model=ConfigResponse, tags=["configuration"])
def runtime_config(request: Request) -> Response:
    settings = settings_of(request)
    return no_store(
        ConfigResponse(
            map=MapConfig(provider="kakao", app_key=settings.kakao_map_app_key),
            default_region="seoul",
            refresh_interval_seconds=60,
            features=FeatureFlags(sse=False, baseline=False),
        )
    )
