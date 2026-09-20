"""관리 API. ADMIN_SECRET이 있을 때만 열린다."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from backend.api.deps import no_store, require_admin, settings_of
from backend.api.schemas import CollectRequest, CollectResponse

router = APIRouter(tags=["admin"], dependencies=[Depends(require_admin)])


@router.post("/admin/collect", response_model=CollectResponse, status_code=202)
async def collect(request: Request, payload: CollectRequest) -> Response:
    """요청 즉시 수집한다. 예산을 소비하므로 사용량을 함께 돌려준다."""
    from backend.collector import create_runtime

    settings = settings_of(request)
    runtime = create_runtime(settings)
    try:
        result = await runtime.collector.collect_once(kind=payload.kind, limit=payload.limit)
    finally:
        await runtime.close()
    return no_store(
        CollectResponse(
            run_id=result.run_id,
            requested=result.requested,
            succeeded=result.succeeded,
            failed=result.failed,
            quota={"used": result.quota_attempts, "limit": settings.seoul_daily_quota or None},
        )
    )
