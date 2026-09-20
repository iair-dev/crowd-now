import json
from pathlib import Path

import pytest

from backend.providers.seoul.mapper import SeoulMappingError, map_response

FIXTURES = Path(__file__).parents[1] / "providers" / "seoul" / "fixtures"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_light_response_maps_population_and_forecast():
    result = map_response(fixture("light.json"))

    assert result.crowd_level == 2
    assert result.ppltn_min == 12000
    assert result.observed_at.isoformat() == "2026-09-20T14:05:00+09:00"
    assert result.demographics["age_rates"]["20"] == 25.4
    assert result.forecasts[0].crowd_level == 3
    assert result.forecasts[0].ppltn_max == 17000
    assert result.raw is None


def test_full_response_maps_detail_blocks():
    result = map_response(fixture("full.json"), include_raw=True)

    assert result.crowd_level == 3
    assert result.traffic["level"] == 2
    assert result.weather["sensible_temp"] == 29.1
    assert result.air["pm10_level"] == "좋음"
    assert result.parking["total_capacity"] == 1260
    assert result.transit["subway"][0]["arrivals"][0]["seconds"] == 120
    assert result.bike["total_parked"] == 12
    assert result.events[0].starts_on.isoformat() == "2026-09-19"
    assert result.raw is not None


def test_missing_optional_fields_are_allowed():
    result = map_response({"LIVE_PPLTN_STTS": {"PPLTN_TIME": "2026-09-20 14:05"}})

    assert result.crowd_level is None
    assert result.weather is None
    assert result.events == []


def test_missing_observed_time_is_rejected():
    with pytest.raises(SeoulMappingError):
        map_response({"LIVE_PPLTN_STTS": [{}]})
