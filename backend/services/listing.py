"""목록·지도용 조회. 필터와 정렬, ETag 계산을 담당한다."""

import hashlib
import json
from datetime import datetime

from backend.api.schemas import (
    CardSummary,
    CrowdState,
    PlaceListResponse,
    PlaceSummary,
)
from backend.domain.time import KST
from backend.services import freshness

SORTS = ("least_crowded", "most_crowded", "name")
STATUS_ORDER = {"fresh": 0, "stale": 1, "unavailable": 2}


def to_summary(row: dict, now: datetime, intervals: tuple[int, int, int]) -> PlaceSummary:
    interval = freshness.interval_for(row["tier"], intervals)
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
        summary=CardSummary(**(row["summary"] or {})),
        freshness=freshness.build(row["observed_at"], row["collected_at"], now, interval),
    )


def sort_key(sort: str):
    """수집 대기·지연 장소는 정렬 방식과 무관하게 뒤로 보낸다."""

    def least(item: PlaceSummary):
        return (STATUS_ORDER[item.freshness.status], item.crowd.level or 99, item.name)

    def most(item: PlaceSummary):
        return (STATUS_ORDER[item.freshness.status], -(item.crowd.level or 0), item.name)

    def by_name(item: PlaceSummary):
        return (STATUS_ORDER[item.freshness.status], item.name)

    return {"least_crowded": least, "most_crowded": most, "name": by_name}[sort]


def build_list(
    region_code: str,
    rows: list[dict],
    *,
    now: datetime,
    intervals: tuple[int, int, int],
    crowd_levels: tuple[int, ...] = (),
    sort: str = "least_crowded",
) -> PlaceListResponse:
    items = [to_summary(row, now, intervals) for row in rows]
    if crowd_levels:
        items = [item for item in items if item.crowd.level in crowd_levels]
    items.sort(key=sort_key(sort))
    return PlaceListResponse(
        region=region_code,
        generated_at=now.astimezone(KST),
        total=len(items),
        items=items,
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
