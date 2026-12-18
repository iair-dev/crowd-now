"""랭킹 계산. fresh 상태 장소만 대상으로 한다."""

from datetime import datetime

from backend.api.schemas import RankingItem, RankingResponse
from backend.domain.time import KST
from backend.services.listing import to_summary

KINDS = ("least_crowded", "most_crowded", "with_events")


def build_rankings(
    kind: str,
    rows: list[dict],
    *,
    now: datetime,
    intervals: tuple[int, int, int],
    full_intervals: tuple[int, int, int],
    limit: int = 10,
) -> RankingResponse:
    items = [to_summary(row, now, intervals, full_intervals) for row in rows]
    fresh = [item for item in items if item.freshness.status == "fresh" and item.crowd.level]
    if kind == "least_crowded":
        fresh.sort(key=lambda item: (item.crowd.level, item.name))
    elif kind == "most_crowded":
        fresh.sort(key=lambda item: (-item.crowd.level, item.name))
    else:
        fresh = [item for item in items if item.summary.event_count]
        fresh.sort(key=lambda item: (-item.summary.event_count, item.name))
    return RankingResponse(
        kind=kind,
        generated_at=now.astimezone(KST),
        items=[
            RankingItem(
                rank=index,
                id=item.id,
                name=item.name,
                category=item.category,
                crowd=item.crowd,
                event_count=item.summary.event_count,
                freshness=item.freshness,
            )
            for index, item in enumerate(fresh[:limit], start=1)
        ],
    )
