"""상세 화면 조립. 최신 요약 + 마지막 full 스냅샷 본문 + 예측 + 행사."""

from datetime import datetime

from backend.api.schemas import (
    AirBlock,
    BikeBlock,
    CrowdState,
    Demographics,
    EventItem,
    ForecastPoint,
    HistoryPoint,
    HistoryResponse,
    ParkingBlock,
    PlaceDetail,
    PlaceIdentity,
    TrafficBlock,
    TransitBlock,
    WeatherBlock,
)
from backend.domain.time import KST
from backend.services import baseline, freshness


def _block(model, value):
    return model(**value) if value else None


def build_detail(
    row: dict,
    forecasts: list[dict],
    events: list[dict],
    *,
    now: datetime,
    intervals: tuple[int, int, int],
    full_intervals: tuple[int, int, int],
) -> PlaceDetail:
    interval = freshness.interval_for(row["tier"], intervals)
    full_interval = freshness.interval_for(row["tier"], full_intervals)
    capabilities = set(row.get("capabilities") or [])
    observed = freshness.build(row["observed_at"], row["collected_at"], now, interval)
    detail_freshness = (
        freshness.build(
            row["detail_observed_at"],
            row["detail_collected_at"],
            now,
            full_interval,
        )
        if row["detail_observed_at"]
        else None
    )
    return PlaceDetail(
        place=PlaceIdentity(
            id=row["id"],
            region=row["region_code"],
            external_code=row["external_code"],
            name=row["name"],
            name_en=row["name_en"],
            category=row["category"],
            lat=row["lat"],
            lng=row["lng"],
            tier=row["tier"],
        ),
        crowd=CrowdState(
            level=row["crowd_level"],
            label=row["crowd_label"],
            message=row["crowd_message"],
            ppltn_min=row["ppltn_min"],
            ppltn_max=row["ppltn_max"],
        ),
        freshness=observed,
        demographics=_block(Demographics, row["demographics"]),
        forecasts=[
            ForecastPoint(
                at=item["forecast_at"].astimezone(KST),
                level=item["crowd_level"],
                label=item["crowd_label"],
                ppltn_min=item["ppltn_min"],
                ppltn_max=item["ppltn_max"],
            )
            for item in forecasts
            if freshness.build(row["observed_at"], item["issued_at"], now, interval).status == "fresh"
        ],
        baseline=baseline.compare(row, row["observed_at"], available=observed.status != "unavailable"),
        weather=_block(WeatherBlock, row["weather"]) if "weather" in capabilities else None,
        air=_block(AirBlock, row["air"]) if "air" in capabilities else None,
        traffic=_block(TrafficBlock, row["traffic"]) if "traffic" in capabilities else None,
        parking=_block(ParkingBlock, row["parking"]) if "parking" in capabilities else None,
        transit=_block(TransitBlock, row["transit"]) if "transit" in capabilities else None,
        bike=_block(BikeBlock, row["bike"]) if "bike" in capabilities else None,
        events=[EventItem(**item) for item in events] if "events" in capabilities else [],
        events_freshness=(
            freshness.build(row["events_collected_at"], row["events_collected_at"], now, full_interval)
            if row["events_collected_at"]
            else None
        ),
        detail_freshness=detail_freshness,
        attribution=row["attribution"],
    )


def build_history(
    place_id: int,
    rows: list[dict],
    *,
    start: datetime,
    end: datetime,
    step: str,
) -> HistoryResponse:
    return HistoryResponse(
        place_id=place_id,
        from_at=start.astimezone(KST),
        to_at=end.astimezone(KST),
        step=step,
        points=[
            HistoryPoint(
                at=item["at"].astimezone(KST),
                level=item["crowd_level"],
                ppltn_min=item["ppltn_min"],
                ppltn_max=item["ppltn_max"],
            )
            for item in rows
        ],
    )
