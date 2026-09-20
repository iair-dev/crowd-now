import pytest
from pydantic import ValidationError

from backend.config import Settings


def test_comma_separated_intervals_are_parsed():
    settings = Settings(
        _env_file=None,
        seoul_light_interval_min="5,10,15",
        seoul_full_interval_min="10,30,60",
    )

    assert settings.seoul_light_interval_min == (5, 10, 15)
    assert settings.seoul_full_interval_min == (10, 30, 60)


def test_interval_requires_three_tiers():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, seoul_light_interval_min="5,10")


def test_blank_key_enables_sample_mode():
    settings = Settings(_env_file=None, seoul_openapi_key="")

    assert settings.sample_mode is True
    assert settings.seoul_api_key == "sample"
