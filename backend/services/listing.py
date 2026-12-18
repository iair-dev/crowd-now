"""목록·지도용 조회. 필터와 정렬, ETag 계산을 담당한다."""

import hashlib
import json
from datetime import datetime

from backend.api.schemas import (
    CardSummary,
    CrowdForecast,
    CrowdState,
    PlaceListResponse,
    PlaceSummary,
)
from backend.domain.time import KST
from backend.services import baseline, freshness

SORTS = ("least_crowded", "most_crowded", "name")
STATUS_ORDER = {"fresh": 0, "stale": 1, "unavailable": 2}


def to_summary(
    row: dict,
    now: datetime,
    intervals: tuple[int, int, int],
    full_intervals: tuple[int, int, int],
) -> PlaceSummary:
    interval = freshness.interval_for(row["tier"], intervals)
    detail = freshness.build(
        row["detail_observed_at"],
        row["detail_collected_at"],
        now,
        freshness.interval_for(row["tier"], full_intervals),
    )
    fields = ("temp", "sensible_temp", "pm10_level", "traffic_level", "parking_free")
    summary = {field: row[field] for field in fields} if detail.status != "unavailable" else {}
    observed = freshness.build(row["observed_at"], row["collected_at"], now, interval)
    return PlaceSummary(
        id=row["id"],
        external_code=row["external_code"],
        name=row["name"],
        name_en=row["name_en"],
        category=row["category"],
        lat=row["lat"],
        lng=row["lng"],
        tier=row["tier"],
        crowd=CrowdState(
            level=row["crowd_level"],
            label=row["crowd_label"],
            ppltn_min=row["ppltn_min"],
            ppltn_max=row["ppltn_max"],
        ),
        summary=CardSummary(
            **summary,
            event_count=row["event_count"],
            events_confirmed=freshness.build(
                row["events_collected_at"],
                row["events_collected_at"],
                now,
                freshness.interval_for(row["tier"], full_intervals),
            ).status
            == "fresh",
        ),
        freshness=observed,
        detail_freshness=detail,
        baseline=baseline.compare(row, row["observed_at"], available=observed.status != "unavailable"),
    )


def sort_key(sort: str, *, forecast: bool = False):
    """수집 대기·지연 장소는 정렬 방식과 무관하게 뒤로 보낸다."""

    def key(item: PlaceSummary):
        level = display_level(item, forecast)
        status = (0 if level else 2) if forecast else STATUS_ORDER[item.freshness.status]
        order = 0 if sort == "name" else (level or 0) * (-1 if sort == "most_crowded" else 1)
        return (status, level is None, order, item.name)

    return key


def display_level(item: PlaceSummary, forecast: bool) -> int | None:
    if forecast:
        return item.forecast.level if item.forecast else None
    return item.crowd.level if item.freshness.status != "unavailable" else None


def build_list(
    region_code: str,
    rows: list[dict],
    *,
    now: datetime,
    intervals: tuple[int, int, int],
    full_intervals: tuple[int, int, int],
    forecasts: list[dict],
    forecast_at: datetime | None = None,
    comparison_ids: tuple[int, ...] = (),
    comparison_rows: tuple[dict, ...] = (),
    crowd_levels: tuple[int, ...] = (),
    sort: str = "least_crowded",
) -> PlaceListResponse:
    points = [
        row
        for row in forecasts
        if freshness.build(
            row["observed_at"],
            row["issued_at"],
            now,
            freshness.interval_for(row["tier"], intervals),
        ).status
        == "fresh"
    ]
    times = sorted({row["forecast_at"].astimezone(KST) for row in points})
    following = forecast_at if forecast_at else (times[0] if times else None)
    by_place = {
        row["place_id"]: CrowdForecast(at=following, level=row["crowd_level"])
        for row in points
        if following is not None and row["forecast_at"] == following
    }
    summaries = {}
    for row in [*rows, *comparison_rows]:
        item = to_summary(row, now, intervals, full_intervals)
        item.forecast = by_place.get(item.id)
        summaries[item.id] = item
    items = [summaries[row["id"]] for row in rows]
    if crowd_levels:
        items = [item for item in items if display_level(item, forecast_at is not None) in crowd_levels]
    items.sort(key=sort_key(sort, forecast=forecast_at is not None))
    return PlaceListResponse(
        region=region_code,
        generated_at=now.astimezone(KST),
        total=len(items),
        items=items,
        forecast_at=following,
        forecast_times=times,
        comparison=[summaries[place_id] for place_id in comparison_ids if place_id in summaries],
    )


# 요청 시각에 따라 매번 달라지는 값은 ETag에서 뺀다. 그대로 두면 내용이 같아도 304가 나오지 않는다.
# 신선도 단계(status)는 남겨 두어 fresh에서 stale로 바뀌면 새 응답을 받게 한다.
VOLATILE_FIELDS = frozenset({"generated_at", "age_seconds"})


def _stable(value: object) -> object:
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if k not in VOLATILE_FIELDS}
    if isinstance(value, list):
        return [_stable(item) for item in value]
    return value


def etag(payload: object) -> str:
    """관측 데이터 기준 해시. 같은 데이터면 요청 시각이 달라도 같은 값이 나온다."""
    body = json.dumps(_stable(payload), sort_keys=True, default=str, ensure_ascii=False)
    return '"' + hashlib.sha256(body.encode("utf-8")).hexdigest()[:20] + '"'
