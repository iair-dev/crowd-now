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


def test_comma_separated_intervals_load_from_environment(monkeypatch):
    monkeypatch.setenv("SEOUL_LIGHT_INTERVAL_MIN", "5,10,15")
    monkeypatch.setenv("SEOUL_FULL_INTERVAL_MIN", "10,30,60")

    settings = Settings(_env_file=None)

    assert settings.seoul_light_interval_min == (5, 10, 15)
    assert settings.seoul_full_interval_min == (10, 30, 60)


def test_comma_separated_intervals_load_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv("SEOUL_LIGHT_INTERVAL_MIN", raising=False)
    monkeypatch.delenv("SEOUL_FULL_INTERVAL_MIN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SEOUL_LIGHT_INTERVAL_MIN=5,10,15\nSEOUL_FULL_INTERVAL_MIN=10,30,60\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.seoul_light_interval_min == (5, 10, 15)
    assert settings.seoul_full_interval_min == (10, 30, 60)
