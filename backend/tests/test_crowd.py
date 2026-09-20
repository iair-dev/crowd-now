from datetime import datetime, timedelta

from backend.domain.crowd import crowd_level, freshness_status
from backend.domain.time import KST


def test_crowd_labels_are_normalized():
    assert [crowd_level(label) for label in ("여유", "보통", "약간 붐빔", "붐빔")] == [1, 2, 3, 4]
    assert crowd_level("알 수 없음") is None


def test_freshness_boundaries():
    now = datetime(2026, 9, 20, 15, 0, tzinfo=KST)
    interval = timedelta(minutes=10)

    assert freshness_status(now - timedelta(minutes=20), now, interval) == "fresh"
    assert freshness_status(now - timedelta(minutes=21), now, interval) == "stale"
    assert freshness_status(now - timedelta(minutes=121), now, interval) == "unavailable"
    assert freshness_status(None, now, interval) == "unavailable"
