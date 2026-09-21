"""신선도 판정. 수집이 티어별 light 주기의 2배를 넘겨 끊기면 stale,
관측 시각이 120분을 넘으면 unavailable. 판정 규칙은 domain.crowd에 있다."""

from datetime import datetime, timedelta

from backend.api.schemas import Freshness
from backend.domain.crowd import freshness_status
from backend.domain.time import KST

DEFAULT_INTERVAL = timedelta(minutes=30)


def build(
    observed_at: datetime | None,
    collected_at: datetime | None,
    now: datetime,
    interval: timedelta = DEFAULT_INTERVAL,
) -> Freshness:
    status = freshness_status(observed_at, collected_at, now, interval or DEFAULT_INTERVAL)
    age = int((now - observed_at).total_seconds()) if observed_at else None
    return Freshness(
        observed_at=observed_at.astimezone(KST) if observed_at else None,
        collected_at=collected_at.astimezone(KST) if collected_at else None,
        age_seconds=max(0, age) if age is not None else None,
        status=status,
    )


def interval_for(tier: int, intervals: tuple[int, int, int]) -> timedelta:
    """티어 주기가 0(비활성)이면 판정 기준으로 기본값을 쓴다."""
    minutes = intervals[tier - 1] if 1 <= tier <= len(intervals) else 0
    return timedelta(minutes=minutes) if minutes > 0 else DEFAULT_INTERVAL
