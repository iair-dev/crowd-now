"""장소 상세와 추이."""

from datetime import timedelta

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from backend.api.deps import cached, database_of, metro_of, no_store, now, settings_of
from backend.api.errors import ApiError
from backend.api.schemas import HistoryResponse, LiveTransit, PlaceDetail
from backend.repositories.places import PlaceQueryRepository
from backend.services.detail import build_detail, build_history
from backend.services.transit import live_transit

router = APIRouter(tags=["places"])
RAW_LIMIT_HOURS = 48


@router.get("/places/{place_id}", response_model=PlaceDetail)
def get_place(request: Request, place_id: int) -> Response:
    repository = PlaceQueryRepository(database_of(request))
    row = repository.get_detail(place_id)
    if row is None:
        raise ApiError("not_found", "장소를 찾을 수 없습니다.")
    moment = now()
    payload = build_detail(
        row,
        repository.forecasts(place_id, now=moment),
        repository.events(place_id, now=moment),
        now=moment,
        intervals=settings_of(request).seoul_light_interval_min,
        full_intervals=settings_of(request).seoul_full_interval_min,
    )
    return cached(request, payload)


@router.get("/places/{place_id}/history", response_model=HistoryResponse)
def get_history(
    request: Request,
    place_id: int,
    hours: int = Query(default=24, ge=1, le=168),
    step: str = "raw",
) -> Response:
    if step not in ("raw", "hour"):
        raise ApiError("invalid_parameter", "step은 raw 또는 hour입니다.")
    repository = PlaceQueryRepository(database_of(request))
    if repository.get_detail(place_id) is None:
        raise ApiError("not_found", "장소를 찾을 수 없습니다.")
    # 긴 구간을 원본으로 주면 응답이 과도하게 커진다. 자동으로 시간 집계로 바꾼다.
    resolved = "hour" if hours > RAW_LIMIT_HOURS else step
    moment = now()
    start = moment - timedelta(hours=hours)
    rows = repository.history(place_id, start=start, end=moment, step=resolved)
    return cached(request, build_history(place_id, rows, start=start, end=moment, step=resolved))


@router.get("/places/{place_id}/transit", response_model=LiveTransit)
async def get_transit(request: Request, place_id: int) -> Response:
    """열차 도착만 조회 시점에 다시 받는다.

    상세 응답에도 도착 정보가 있지만 그 값은 수집 시각의 것이다. "3분 후"는 곧
    거짓이 되므로 화면이 이 경로를 따로 짧은 주기로 부른다. 캐시하면 안 되는
    유일한 데이터라 no-store로 돌려준다.
    """
    repository = PlaceQueryRepository(database_of(request))
    row = repository.get_detail(place_id)
    if row is None:
        raise ApiError("not_found", "장소를 찾을 수 없습니다.")
    stored = row["transit"] if "transit" in set(row.get("capabilities") or []) else None
    return no_store(await live_transit(stored, metro_of(request)))
