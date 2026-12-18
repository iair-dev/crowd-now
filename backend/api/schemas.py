"""API 응답 스키마. docs/04-api-spec.md와 같은 구조를 유지한다.

datetime은 KST aware 값으로 넣으면 `2026-09-20T14:05:00+09:00` 형태로 직렬화된다.
변환은 services 계층에서 하고 여기서는 타입만 선언한다.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

FreshnessStatus = Literal["fresh", "stale", "unavailable"]


class Freshness(BaseModel):
    observed_at: datetime | None = None
    collected_at: datetime | None = None
    age_seconds: int | None = None
    status: FreshnessStatus


class CrowdState(BaseModel):
    level: int | None = None
    label: str | None = None
    message: str | None = None
    ppltn_min: int | None = None
    ppltn_max: int | None = None


class CardSummary(BaseModel):
    temp: float | None = None
    sensible_temp: float | None = None
    pm10_level: str | None = None
    traffic_level: int | None = None
    parking_free: int | None = None
    event_count: int = 0
    events_confirmed: bool = False


class CrowdForecast(BaseModel):
    at: datetime
    level: int


class Baseline(BaseModel):
    """같은 요일·시간대의 최근 8주 평소. `sample_count`는 유효한 주의 수다."""

    avg_level: float | None = None
    median_ppltn: int | None = None
    relative: Literal["quieter", "similar", "busier"] | None = None
    sample_count: int = 0


class PlaceSummary(BaseModel):
    id: int
    external_code: str
    name: str
    name_en: str | None = None
    category: str
    lat: float
    lng: float
    tier: int
    crowd: CrowdState
    summary: CardSummary
    freshness: Freshness
    forecast: CrowdForecast | None = None
    detail_freshness: Freshness | None = None
    baseline: Baseline | None = None


class PlaceListResponse(BaseModel):
    region: str
    generated_at: datetime
    total: int
    items: list[PlaceSummary]
    forecast_at: datetime | None = None
    forecast_times: list[datetime] = []
    comparison: list[PlaceSummary] = []


class Coordinates(BaseModel):
    lat: float
    lng: float


class RegionSummary(BaseModel):
    code: str
    name: str
    name_en: str | None = None
    center: Coordinates
    default_zoom: int
    capabilities: list[str]
    attribution: str
    place_count: int
    freshness: Freshness


class RegionListResponse(BaseModel):
    items: list[RegionSummary]


class PlaceIdentity(BaseModel):
    id: int
    region: str
    external_code: str
    name: str
    name_en: str | None = None
    category: str
    lat: float
    lng: float
    tier: int


class Demographics(BaseModel):
    male_rate: float | None = None
    female_rate: float | None = None
    age_rates: dict[str, float | None] = {}
    resident_rate: float | None = None
    non_resident_rate: float | None = None
    replaced: bool | None = None


class ForecastPoint(BaseModel):
    at: datetime
    level: int | None = None
    label: str | None = None
    ppltn_min: int | None = None
    ppltn_max: int | None = None


class HourlyWeather(BaseModel):
    at: str | None = None
    temp: float | None = None
    precip_chance: float | None = None
    sky: str | None = None


class WeatherBlock(BaseModel):
    temp: float | None = None
    sensible_temp: float | None = None
    max_temp: float | None = None
    min_temp: float | None = None
    humidity: float | None = None
    wind_speed: float | None = None
    precip_type: str | None = None
    precip_msg: str | None = None
    uv_level: str | None = None
    uv_msg: str | None = None
    sunrise: str | None = None
    sunset: str | None = None
    observed_at: str | None = None
    hourly: list[HourlyWeather] = []


class AirBlock(BaseModel):
    pm10: float | None = None
    pm10_level: str | None = None
    pm25: float | None = None
    pm25_level: str | None = None
    index_label: str | None = None
    main: str | None = None
    message: str | None = None


class TrafficBlock(BaseModel):
    level: int | None = None
    label: str | None = None
    avg_speed_kmh: float | None = None
    message: str | None = None
    observed_at: str | None = None


class ParkingLot(BaseModel):
    code: str | None = None
    name: str | None = None
    capacity: int | None = None
    occupied: int | None = None
    realtime: bool = False
    observed_at: str | None = None
    paid: bool | None = None
    lat: float | None = None
    lng: float | None = None


class ParkingBlock(BaseModel):
    realtime_count: int = 0
    total_capacity: int | None = None
    total_occupied: int | None = None
    lots: list[ParkingLot] = []


class SubwayArrival(BaseModel):
    route: str | None = None
    direction: str | None = None
    message: str | None = None
    status: str | None = None
    seconds: int | None = None


class SubwayStation(BaseModel):
    station: str | None = None
    line: str | None = None
    lat: float | None = None
    lng: float | None = None
    arrivals: list[SubwayArrival] = []


class BusArrival(BaseModel):
    route: str | None = None
    message: str | None = None


class BusStop(BaseModel):
    stop: str | None = None
    ars_id: str | None = None
    lat: float | None = None
    lng: float | None = None
    arrivals: list[BusArrival] = []


class TransitBlock(BaseModel):
    subway: list[SubwayStation] = []
    bus: list[BusStop] = []


class LiveTransit(BaseModel):
    """조회 시점에 다시 받은 도착 정보. `live`가 false면 수집해 둔 값이다."""

    subway: list[SubwayStation] = []
    live: bool = False
    received_at: datetime | None = None


class BikeStation(BaseModel):
    id: str | None = None
    name: str | None = None
    parked: int | None = None
    racks: int | None = None
    lat: float | None = None
    lng: float | None = None


class BikeBlock(BaseModel):
    total_parked: int | None = None
    stations: list[BikeStation] = []


class EventItem(BaseModel):
    external_key: str | None = None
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
    # 서울시 문화행사 정보에서 보완한 값. 연결되지 않으면 비어 있다.
    fee: str | None = None
    hours: str | None = None
    category: str | None = None


class ExploreEvent(EventItem):
    external_key: str
    place_id: int
    place_name: str


class ExploreEvents(BaseModel):
    today: date
    weekend_start: date
    weekend_end: date
    starting_today: list[ExploreEvent]
    ending_this_weekend: list[ExploreEvent]
    free_today: list[ExploreEvent]


class PlaceDetail(BaseModel):
    place: PlaceIdentity
    crowd: CrowdState
    freshness: Freshness
    demographics: Demographics | None = None
    forecasts: list[ForecastPoint] = []
    baseline: Baseline | None = None
    weather: WeatherBlock | None = None
    air: AirBlock | None = None
    traffic: TrafficBlock | None = None
    parking: ParkingBlock | None = None
    transit: TransitBlock | None = None
    bike: BikeBlock | None = None
    events: list[EventItem] = []
    detail_freshness: Freshness | None = None
    attribution: str
    events_freshness: Freshness | None = None


class HistoryPoint(BaseModel):
    at: datetime
    level: int | None = None
    ppltn_min: int | None = None
    ppltn_max: int | None = None


class HistoryResponse(BaseModel):
    place_id: int
    from_at: datetime
    to_at: datetime
    step: Literal["raw", "hour"]
    points: list[HistoryPoint]


class RankingItem(BaseModel):
    rank: int
    id: int
    name: str
    category: str
    crowd: CrowdState
    event_count: int = 0
    freshness: Freshness


class RankingResponse(BaseModel):
    kind: str
    generated_at: datetime
    items: list[RankingItem]


class MapConfig(BaseModel):
    provider: str
    app_key: str


class FeatureFlags(BaseModel):
    sse: bool = False
    baseline: bool = False


class ConfigResponse(BaseModel):
    map: MapConfig
    default_region: str
    refresh_interval_seconds: int
    features: FeatureFlags


class ProviderHealth(BaseModel):
    mode: str
    last_success_at: datetime | None = None
    lag_seconds: int | None = None
    quota: dict[str, int | str | None] = {}


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "down"]
    db: str
    providers: dict[str, ProviderHealth]
    version: str


class CollectRequest(BaseModel):
    kind: Literal["light", "full"] = "light"
    limit: int = 1
    place_ids: list[int] | None = None


class CollectResponse(BaseModel):
    run_id: int | None
    requested: int
    succeeded: int
    failed: int
    quota: dict[str, int | None]


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
