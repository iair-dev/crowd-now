from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class RegionSeed:
    code: str
    name: str
    name_en: str | None
    center_lat: float
    center_lng: float
    default_zoom: int
    capabilities: tuple[str, ...]
    attribution: str


@dataclass(frozen=True, slots=True)
class PlaceSeed:
    external_code: str
    name: str
    name_en: str | None
    category: str
    lat: float
    lng: float
    tier: int


@dataclass(frozen=True, slots=True)
class Forecast:
    forecast_at: datetime
    crowd_level: int | None
    crowd_label: str | None
    ppltn_min: int | None
    ppltn_max: int | None


@dataclass(frozen=True, slots=True)
class EventItem:
    external_key: str
    name: str
    period_text: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    venue: str | None = None
    lat: float | None = None
    lng: float | None = None
    is_free: bool | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    extra: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class PlaceObservation:
    observed_at: datetime
    crowd_level: int | None
    crowd_label: str | None
    crowd_message: str | None
    ppltn_min: int | None
    ppltn_max: int | None
    demographics: dict[str, Any] | None = None
    traffic: dict[str, Any] | None = None
    weather: dict[str, Any] | None = None
    air: dict[str, Any] | None = None
    parking: dict[str, Any] | None = None
    transit: dict[str, Any] | None = None
    bike: dict[str, Any] | None = None
    commercial: dict[str, Any] | None = None
    forecasts: list[Forecast] = field(default_factory=list)
    events: list[EventItem] = field(default_factory=list)
    raw: dict[str, Any] | None = None
    events_available: bool = True
