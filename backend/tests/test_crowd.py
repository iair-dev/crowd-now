from datetime import datetime, timedelta

from backend.domain.crowd import crowd_level, freshness_status
from backend.domain.time import KST


def test_crowd_labels_are_normalized():
    assert [crowd_level(label) for label in ("여유", "보통", "약간 붐빔", "붐빔")] == [1, 2, 3, 4]
    assert crowd_level("알 수 없음") is None


def test_freshness_boundaries():
    now = datetime(2026, 9, 20, 15, 0, tzinfo=KST)
    interval = timedelta(minutes=10)
    observed = now - timedelta(minutes=35)

    def status(collected_minutes_ago, observed_at=observed):
        collected = now - timedelta(minutes=collected_minutes_ago)
        return freshness_status(observed_at, collected, now, interval)

    assert status(20) == "fresh"
    assert status(21) == "stale"
    assert freshness_status(None, now, now, interval) == "unavailable"


def test_출처_공개_지연은_stale로_보지_않는다():
    # 출처는 관측 30분 뒤에 값을 공개한다. 5분마다 받아와도 관측 시각은 늘 30분 전이므로
    # 관측 시각으로 판정하면 모든 장소가 영원히 stale이 된다.
    now = datetime(2026, 9, 20, 15, 0, tzinfo=KST)
    interval = timedelta(minutes=5)
    observed = now - timedelta(minutes=32)
    assert freshness_status(observed, now - timedelta(minutes=1), now, interval) == "fresh"


def test_수집이_끊기면_관측이_최근이어도_stale이다():
    now = datetime(2026, 9, 20, 15, 0, tzinfo=KST)
    interval = timedelta(minutes=5)
    observed = now - timedelta(minutes=2)
    assert freshness_status(observed, now - timedelta(minutes=11), now, interval) == "stale"


def test_출처가_멈추면_수집이_돌아도_결국_버린다():
    # 응답은 오는데 값이 갱신되지 않는 경우다. 수집 시각만 보면 영원히 fresh가 된다.
    now = datetime(2026, 9, 20, 15, 0, tzinfo=KST)
    interval = timedelta(minutes=5)
    assert (
        freshness_status(now - timedelta(minutes=121), now, now, interval) == "unavailable"
    )
