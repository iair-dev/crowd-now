"""지역 목록과 지역별 장소 목록."""

from datetime import timedelta

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from pydantic import AwareDatetime

from backend.api.deps import cached, database_of, now, settings_of
from backend.api.errors import ApiError
from backend.api.schemas import (
    Coordinates,
    ExploreEvents,
    PlaceListResponse,
    RankingResponse,
    RegionListResponse,
    RegionSummary,
)
from backend.domain.time import KST
from backend.repositories.places import PlaceQueryRepository
from backend.repositories.regions import RegionRepository
from backend.services import freshness as freshness_service
from backend.services.explore import build_explore_events
from backend.services.listing import SORTS, build_list
from backend.services.rankings import KINDS, build_rankings

router = APIRouter(tags=["regions"])


def _split(value: str | None) -> tuple[str, ...]:
    return tuple(part.strip() for part in (value or "").split(",") if part.strip())


def _levels(value: str | None) -> tuple[int, ...]:
    result = []
    for part in _split(value):
        if not part.isdigit() or not 1 <= int(part) <= 4:
            raise ApiError("invalid_parameter", "crowd_level은 1~4 사이의 값입니다.")
        result.append(int(part))
    return tuple(result)


def _comparison(value: str | None) -> tuple[int, ...]:
    parts = _split(value)
    if len(parts) > 3 or any(
        not part.isascii() or not part.isdecimal() or not 0 < int(part) <= 2_147_483_647 for part in parts
    ):
        raise ApiError("invalid_parameter", "비교 장소 ID는 최대 3개까지 선택할 수 있습니다.")
    return tuple(dict.fromkeys(map(int, parts)))


@router.get("/regions", response_model=RegionListResponse)
def list_regions(request: Request) -> Response:
    rows = RegionRepository(database_of(request)).list_regions()
    moment = now()
    items = [
        RegionSummary(
            code=row["code"],
            name=row["name"],
            name_en=row["name_en"],
            center=Coordinates(lat=row["center_lat"], lng=row["center_lng"]),
            default_zoom=row["default_zoom"],
            capabilities=row["capabilities"] or [],
            attribution=row["attribution"],
            place_count=row["place_count"],
            freshness=freshness_service.build(row["latest_observed_at"], row["latest_collected_at"], moment),
        )
        for row in rows
    ]
    return cached(request, RegionListResponse(items=items))


@router.get("/regions/{code}/places", response_model=PlaceListResponse)
def list_places(
    request: Request,
    code: str,
    category: str | None = None,
    crowd_level: str | None = None,
    sort: str = "least_crowded",
    q: str = Query(default="", max_length=60),
    forecast_at: AwareDatetime | None = None,
    compare: str | None = Query(default=None, max_length=32),
) -> Response:
    if sort not in SORTS:
        raise ApiError("invalid_parameter", f"sort는 {', '.join(SORTS)} 중 하나입니다.")
    database = database_of(request)
    if RegionRepository(database).get(code) is None:
        raise ApiError("not_found", "지역을 찾을 수 없습니다.")
    moment = now()
    if forecast_at is not None:
        forecast_at = forecast_at.astimezone(KST)
        if not moment < forecast_at <= moment + timedelta(hours=12):
            raise ApiError("invalid_parameter", "현재부터 12시간 이내의 예상 시각을 선택해 주세요.")
    repository = PlaceQueryRepository(database)
    rows = repository.list_with_latest(
        code,
        categories=_split(category),
        query=q.strip(),
        now=moment,
    )
    comparison_ids = _comparison(compare)
    matching_ids = {row["id"] for row in rows}
    missing_ids = tuple(ident for ident in comparison_ids if ident not in matching_ids)
    comparison_rows = (
        repository.list_with_latest(code, place_ids=missing_ids, now=moment) if missing_ids else []
    )
    payload = build_list(
        code,
        rows,
        now=moment,
        intervals=settings_of(request).seoul_light_interval_min,
        full_intervals=settings_of(request).seoul_full_interval_min,
        forecasts=repository.region_forecasts(code, moment),
        forecast_at=forecast_at,
        crowd_levels=_levels(crowd_level),
        sort=sort,
        comparison_ids=comparison_ids,
        comparison_rows=tuple(comparison_rows),
    )
    return cached(request, payload)


@router.get("/regions/{code}/events", response_model=ExploreEvents)
def explore_events(request: Request, code: str) -> Response:
    database = database_of(request)
    if RegionRepository(database).get(code) is None:
        raise ApiError("not_found", "지역을 찾을 수 없습니다.")
    moment = now()
    rows = PlaceQueryRepository(database).region_events(code, now=moment)
    return cached(request, build_explore_events(rows, moment))


@router.get("/regions/{code}/rankings", response_model=RankingResponse)
def rankings(
    request: Request,
    code: str,
    kind: str,
    category: str | None = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> Response:
    if kind not in KINDS:
        raise ApiError("invalid_parameter", f"kind는 {', '.join(KINDS)} 중 하나입니다.")
    database = database_of(request)
    if RegionRepository(database).get(code) is None:
        raise ApiError("not_found", "지역을 찾을 수 없습니다.")
    moment = now()
    rows = PlaceQueryRepository(database).list_with_latest(code, categories=_split(category), now=moment)
    payload = build_rankings(
        kind,
        rows,
        now=moment,
        intervals=settings_of(request).seoul_light_interval_min,
        full_intervals=settings_of(request).seoul_full_interval_min,
        limit=limit,
    )
    return cached(request, payload)
