import json
from pathlib import Path

import pytest

from backend.providers.seoul.mapper import SeoulMappingError, map_response

FIXTURES = Path(__file__).parents[1] / "providers" / "seoul" / "fixtures"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_light_response_maps_population_and_forecast():
    result = map_response(fixture("light.json"), expected_external_code="POI009")

    assert result.crowd_level == 1
    assert result.ppltn_min == 8500
    assert result.observed_at.isoformat() == "2026-09-20T22:30:00+09:00"
    assert result.demographics["age_rates"]["20"] == 26.8
    assert len(result.forecasts) == 12
    assert result.forecasts[0].crowd_level == 1
    assert result.forecasts[0].ppltn_max == 6500
    assert result.raw is None


def test_full_response_maps_detail_blocks():
    result = map_response(fixture("full.json"), include_raw=True, expected_external_code="POI009")

    assert result.crowd_level == 1
    assert result.traffic["level"] == 2
    assert result.traffic["observed_at"] == "2026-09-20T22:55:00+09:00"
    assert result.weather["hourly"][0]["precip_chance"] == 0
    assert result.air["pm10_level"] == "보통"
    assert result.parking["realtime_count"] == 1
    assert result.parking["total_capacity"] == 1260
    assert result.parking["total_occupied"] == 123
    assert result.transit["subway"][0]["lat"] == 37.575762
    assert result.transit["subway"][0]["arrivals"][0]["message"] == "5분 30초 후 (을지로3가)"
    assert result.transit["subway"][0]["arrivals"][0]["status"] == "운행중"
    assert result.transit["bus"][0]["lng"] == 126.9763534416
    assert result.bike["stations"][0]["lat"] == 37.56989288
    assert result.bike["stations"][0]["lng"] == 126.97756958
    assert result.events[0].starts_on.isoformat() == "2026-09-12"
    assert result.events[0].is_free is True
    assert result.commercial["observed_at"] == "2026-09-20T22:40:00+09:00"
    assert result.raw is not None


def test_missing_optional_fields_are_allowed():
    result = map_response({"LIVE_PPLTN_STTS": {"PPLTN_TIME": "2026-09-20 14:05"}})

    assert result.crowd_level is None
    assert result.weather is None
    assert result.events == []


def test_event_sessions_with_distinct_links_have_distinct_keys():
    session = {"EVENT_NM": "주말 공연", "EVENT_PERIOD": "2026-09-21", "EVENT_PLACE": "공연장"}
    result = map_response(
        {
            "LIVE_PPLTN_STTS": {"PPLTN_TIME": "2026-09-20 14:05"},
            "EVENT_STTS": [
                {**session, "URL": "https://example.org/event?session=1"},
                {**session, "URL": "https://example.org/event?session=2"},
            ],
        }
    )
    assert len({event.external_key for event in result.events}) == 2


def test_missing_observed_time_is_rejected():
    with pytest.raises(SeoulMappingError):
        map_response({"LIVE_PPLTN_STTS": [{}]})


def test_mismatched_place_code_is_rejected():
    with pytest.raises(SeoulMappingError, match="expected=POI999, actual=POI009"):
        map_response(fixture("light.json"), expected_external_code="POI999")
