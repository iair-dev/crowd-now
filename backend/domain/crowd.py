from datetime import datetime, timedelta

CROWD_LEVELS = {"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4}
TRAFFIC_LEVELS = {"원활": 1, "서행": 2, "정체": 3}


def crowd_level(label: str | None) -> int | None:
    return CROWD_LEVELS.get((label or "").strip())


def traffic_level(label: str | None) -> int | None:
    return TRAFFIC_LEVELS.get((label or "").strip())


def freshness_status(observed_at: datetime | None, now: datetime, interval: timedelta) -> str:
    if observed_at is None or now - observed_at > timedelta(minutes=120):
        return "unavailable"
    if now - observed_at > interval * 2:
        return "stale"
    return "fresh"
