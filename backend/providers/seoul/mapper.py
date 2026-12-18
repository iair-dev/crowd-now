import hashlib
import re
from datetime import date
from typing import Any

from backend.domain.crowd import crowd_level, traffic_level
from backend.domain.models import EventItem, Forecast, PlaceObservation
from backend.domain.time import parse_kst


class SeoulMappingError(ValueError):
    pass


def _first(value: object) -> dict[str, Any]:
    if isinstance(value, list):
        return next((item for item in value if isinstance(item, dict)), {})
    return value if isinstance(value, dict) else {}


def _items(value: object) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _root(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("CITYDATA", "SeoulRtd.citydata", "SeoulRtd.citydata_ppltn"):
        if key in payload:
            candidate = _first(payload[key])
            return candidate or payload
    return payload


def _number(value: object, kind: type[int] | type[float] = float) -> int | float | None:
    if value in (None, "", "-"):
        return None
    try:
        return kind(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _text(value: object) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _bool(value: object) -> bool | None:
    text = str(value).strip().upper() if value is not None else ""
    if text in {"Y", "YES", "무료"}:
        return True
    if text in {"N", "NO", "유료"}:
        return False
    return None


def _period(value: object) -> tuple[date | None, date | None]:
    text = _text(value)
    if not text:
        return None, None
    found = re.findall(r"(\d{4})[.-](\d{1,2})[.-](\d{1,2})", text)
    parsed: list[date] = []
    for year, month, day in found[:2]:
        try:
            parsed.append(date(int(year), int(month), int(day)))
        except ValueError:
            pass
    return (parsed[0] if parsed else None, parsed[1] if len(parsed) > 1 else None)


def _population(root: dict[str, Any]) -> dict[str, Any]:
    return _first(root.get("LIVE_PPLTN_STTS")) or root


def _forecasts(population: dict[str, Any]) -> list[Forecast]:
    result = []
    for item in _items(population.get("FCST_PPLTN")):
        at = parse_kst(item.get("FCST_TIME"))
        if at is None:
            continue
        label = _text(item.get("FCST_CONGEST_LVL"))
        result.append(
            Forecast(
                forecast_at=at,
                crowd_level=crowd_level(label),
                crowd_label=label,
                ppltn_min=_number(item.get("FCST_PPLTN_MIN"), int),
                ppltn_max=_number(item.get("FCST_PPLTN_MAX"), int),
            )
        )
    return result


def _demographics(population: dict[str, Any]) -> dict[str, Any] | None:
    values = {
        "male_rate": _number(population.get("MALE_PPLTN_RATE")),
        "female_rate": _number(population.get("FEMALE_PPLTN_RATE")),
        "age_rates": {str(age): _number(population.get(f"PPLTN_RATE_{age}")) for age in range(0, 80, 10)},
        "resident_rate": _number(population.get("RESNT_PPLTN_RATE")),
        "non_resident_rate": _number(population.get("NON_RESNT_PPLTN_RATE")),
        "replaced": _bool(population.get("REPLACE_YN")),
    }
    meaningful = [values["male_rate"], values["female_rate"], *values["age_rates"].values()]
    return values if any(value is not None for value in meaningful) else None


def _traffic(root: dict[str, Any]) -> dict[str, Any] | None:
    block = _first(root.get("ROAD_TRAFFIC_STTS"))
    avg = _first(block.get("AVG_ROAD_DATA")) or block
    label = _text(avg.get("ROAD_TRAFFIC_IDX"))
    if not avg:
        return None
    return {
        "level": traffic_level(label),
        "label": label,
        "avg_speed_kmh": _number(avg.get("ROAD_TRAFFIC_SPD")),
        "message": _text(avg.get("ROAD_MSG")),
        "observed_at": _iso_or_none(avg.get("ROAD_TRAFFIC_TIME") or avg.get("ROAD_TRFFIC_TIME")),
    }


def _weather_air(root: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    item = _first(root.get("WEATHER_STTS"))
    if not item:
        return None, None
    hourly = []
    for point in _items(item.get("FCST24HOURS")):
        chance = _number(point.get("RAIN_CHANCE"))
        hourly.append(
            {
                "at": _iso_or_none(point.get("FCST_DT") or point.get("FCST_TIME")),
                "temp": _number(point.get("TEMP")),
                "precip_chance": chance if chance is not None else _number(point.get("PRECPT_PROB")),
                "sky": _text(point.get("SKY_STTS")),
            }
        )
    weather = {
        "temp": _number(item.get("TEMP")),
        "sensible_temp": _number(item.get("SENSIBLE_TEMP")),
        "max_temp": _number(item.get("MAX_TEMP")),
        "min_temp": _number(item.get("MIN_TEMP")),
        "humidity": _number(item.get("HUMIDITY")),
        "wind_speed": _number(item.get("WIND_SPD")),
        "precip_type": _text(item.get("PRECPT_TYPE")),
        "precip_msg": _text(item.get("PCP_MSG")),
        "uv_level": _text(item.get("UV_INDEX_LVL")),
        "uv_msg": _text(item.get("UV_MSG")),
        "sunrise": _text(item.get("SUNRISE")),
        "sunset": _text(item.get("SUNSET")),
        "observed_at": _iso_or_none(item.get("WEATHER_TIME")),
        "hourly": hourly,
    }
    air = {
        "pm10": _number(item.get("PM10")),
        "pm10_level": _text(item.get("PM10_INDEX")),
        "pm25": _number(item.get("PM25")),
        "pm25_level": _text(item.get("PM25_INDEX")),
        "index_label": _text(item.get("AIR_IDX")),
        "main": _text(item.get("AIR_IDX_MAIN")),
        "message": _text(item.get("AIR_MSG")),
    }
    return weather, air


def _parking(root: dict[str, Any]) -> dict[str, Any] | None:
    lots = []
    for item in _items(root.get("PRK_STTS")):
        realtime = _text(item.get("CUR_PRK_YN")) == "Y"
        lots.append(
            {
                "code": _text(item.get("PRK_CD")),
                "name": _text(item.get("PRK_NM")),
                "capacity": _number(item.get("CPCTY"), int),
                "occupied": _number(item.get("CUR_PRK_CNT"), int),
                "realtime": realtime,
                "observed_at": _iso_or_none(item.get("CUR_PRK_TIME")),
                "paid": _bool(item.get("PAY_YN")),
                "lat": _number(item.get("LAT")),
                "lng": _number(item.get("LNG")),
            }
        )
    if not lots:
        return None
    occupied_pairs = [
        (item["capacity"], item["occupied"])
        for item in lots
        if item["realtime"]
        and item["capacity"] is not None
        and item["capacity"] >= 0
        and item["occupied"] is not None
        and item["occupied"] >= 0
    ]
    return {
        "lots": lots,
        "realtime_count": len(occupied_pairs),
        "total_capacity": sum(capacity for capacity, _ in occupied_pairs),
        "total_occupied": sum(occupied for _, occupied in occupied_pairs),
    }


def _transit(root: dict[str, Any]) -> dict[str, Any] | None:
    subway = []
    for item in _items(root.get("SUB_STTS")):
        arrivals = [
            {
                "route": _text(row.get("SUB_ROUTE_NM")),
                "direction": _text(row.get("SUB_DIR")),
                "message": _text(row.get("SUB_ARMG1") or row.get("SUB_ARVL_MSG")),
                "status": _text(row.get("SUB_ARVINFO")),
                "seconds": _number(row.get("SUB_ARVTIME"), int),
            }
            for row in _items(item.get("SUB_DETAIL"))[:4]
        ]
        subway.append(
            {
                "station": _text(item.get("SUB_STN_NM")),
                "line": _text(item.get("SUB_STN_LINE")),
                "lat": _number(item.get("SUB_STN_Y")),
                "lng": _number(item.get("SUB_STN_X")),
                "arrivals": arrivals,
            }
        )
    bus = []
    for item in _items(root.get("BUS_STN_STTS")):
        arrivals = [
            {"route": _text(row.get("RTE_NM")), "message": _text(row.get("BUS_ARVL_MSG"))}
            for row in _items(item.get("BUS_DETAIL"))[:4]
        ]
        bus.append(
            {
                "stop": _text(item.get("BUS_STN_NM")),
                "ars_id": _text(item.get("BUS_ARS_ID")),
                "lat": _number(item.get("BUS_STN_Y")),
                "lng": _number(item.get("BUS_STN_X")),
                "arrivals": arrivals,
            }
        )
    return {"subway": subway, "bus": bus} if subway or bus else None


def _bike(root: dict[str, Any]) -> dict[str, Any] | None:
    stations = []
    for item in _items(root.get("SBIKE_STTS")):
        stations.append(
            {
                "id": _text(item.get("SBIKE_SPOT_ID")),
                "name": _text(item.get("SBIKE_SPOT_NM")),
                "parked": _number(item.get("SBIKE_PARKING_CNT"), int),
                "racks": _number(item.get("SBIKE_RACK_CNT"), int),
                "lat": _number(item.get("SBIKE_Y")),
                "lng": _number(item.get("SBIKE_X")),
            }
        )
    return (
        {"stations": stations, "total_parked": sum(item["parked"] or 0 for item in stations)}
        if stations
        else None
    )


def _events(root: dict[str, Any]) -> list[EventItem]:
    result = []
    for item in _items(root.get("EVENT_STTS")):
        name = _text(item.get("EVENT_NM"))
        if not name:
            continue
        period = _text(item.get("EVENT_PERIOD"))
        venue = _text(item.get("EVENT_PLACE"))
        starts_on, ends_on = _period(period)
        url = _text(item.get("URL"))
        key = hashlib.sha1(f"{name}|{period or ''}|{venue or ''}|{url or ''}".encode()).hexdigest()[:16]
        pay = _text(item.get("PAY_YN"))
        result.append(
            EventItem(
                external_key=key,
                name=name,
                period_text=period,
                starts_on=starts_on,
                ends_on=ends_on,
                venue=venue,
                lat=_number(item.get("EVENT_Y")),
                lng=_number(item.get("EVENT_X")),
                is_free=True if pay in {"N", "무료"} else False if pay in {"Y", "유료"} else None,
                url=url,
                thumbnail_url=_text(item.get("THUMBNAIL")),
            )
        )
    return result


def _commercial(root: dict[str, Any]) -> dict[str, Any] | None:
    item = _first(root.get("LIVE_CMRCL_STTS"))
    if not item:
        return None
    return {
        "level": _text(item.get("AREA_CMRCL_LVL")),
        "payment_count": _number(item.get("AREA_SH_PAYMENT_CNT"), int),
        "payment_amount_min": _number(item.get("AREA_SH_PAYMENT_AMT_MIN"), int),
        "payment_amount_max": _number(item.get("AREA_SH_PAYMENT_AMT_MAX"), int),
        "observed_at": _iso_or_none(item.get("CMRCL_TIME")),
        "categories": _items(item.get("CMRCL_RSB")),
    }


def _iso_or_none(value: object) -> str | None:
    parsed = parse_kst(value)
    return parsed.isoformat() if parsed else _text(value)


def map_response(
    payload: dict[str, Any],
    *,
    include_raw: bool = False,
    expected_external_code: str | None = None,
) -> PlaceObservation:
    root = _root(payload)
    actual_external_code = _text(root.get("AREA_CD"))
    if expected_external_code and actual_external_code != expected_external_code:
        detail = f"expected={expected_external_code}, actual={actual_external_code}"
        raise SeoulMappingError(f"요청 장소 코드와 응답이 다릅니다: {detail}")
    population = _population(root)
    observed_at = parse_kst(population.get("PPLTN_TIME"))
    if observed_at is None:
        raise SeoulMappingError("응답에 유효한 PPLTN_TIME이 없습니다")
    label = _text(population.get("AREA_CONGEST_LVL"))
    weather, air = _weather_air(root)
    events = _events(root)
    return PlaceObservation(
        observed_at=observed_at,
        crowd_level=crowd_level(label),
        crowd_label=label,
        crowd_message=_text(population.get("AREA_CONGEST_MSG")),
        ppltn_min=_number(population.get("AREA_PPLTN_MIN"), int),
        ppltn_max=_number(population.get("AREA_PPLTN_MAX"), int),
        demographics=_demographics(population),
        traffic=_traffic(root),
        weather=weather,
        air=air,
        parking=_parking(root),
        transit=_transit(root),
        bike=_bike(root),
        commercial=_commercial(root),
        forecasts=_forecasts(population),
        events=events,
        raw=payload if include_raw else None,
        events_available=bool(events) or root.get("EVENT_STTS") == [],
    )
