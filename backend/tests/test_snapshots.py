"""스냅샷 저장의 순수 함수 단위 테스트.

저장 트랜잭션 자체(중복 관측 처리, latest 우선순위, forecasts·events 반영)는
가짜 커넥션으로 흉내 내면 psycopg의 실제 동작과 어긋나므로
`test_snapshots_integration.py`에서 실제 PostgreSQL로 검증한다.
"""

from datetime import UTC, datetime

from backend.domain.models import EventItem, Forecast, PlaceObservation
from backend.repositories.snapshots import build_summary

NOW = datetime(2026, 9, 21, 1, 0, tzinfo=UTC)


def observation(*, realtime_count: int = 1, **overrides) -> PlaceObservation:
    values = {
        "observed_at": NOW,
        "crowd_level": 2,
        "crowd_label": "보통",
        "crowd_message": "보통입니다",
        "ppltn_min": 100,
        "ppltn_max": 200,
        "weather": {"temp": 22.1, "sensible_temp": 21.5},
        "air": {"pm10_level": "좋음"},
        "traffic": {"level": 3},
        "parking": {"realtime_count": realtime_count, "total_capacity": 100, "total_occupied": 30},
        "forecasts": [Forecast(NOW, 2, "보통", 100, 200)],
        "events": [EventItem("event-1", "행사")],
    }
    values.update(overrides)
    return PlaceObservation(**values)


def test_summary_collects_card_fields():
    summary = build_summary(observation())

    assert summary == {
        "temp": 22.1,
        "sensible_temp": 21.5,
        "pm10_level": "좋음",
        "traffic_level": 3,
        "parking_free": 70,
        "event_count": 1,
    }


def test_summary_omits_parking_free_without_realtime_lots():
    assert build_summary(observation(realtime_count=0))["parking_free"] is None


def test_summary_tolerates_missing_blocks():
    summary = build_summary(
        observation(weather=None, air=None, traffic=None, parking=None, events=[])
    )

    assert summary == {
        "temp": None,
        "sensible_temp": None,
        "pm10_level": None,
        "traffic_level": None,
        "parking_free": None,
        "event_count": 0,
    }
