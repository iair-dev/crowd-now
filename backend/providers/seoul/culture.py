"""서울시 문화행사 정보(culturalEventInfo) 정규화.

실시간 도시데이터의 행사는 같은 문화포털 상세 주소(cultcode)를 가리킨다. 이 값으로 연결해
도시데이터에 없는 요금·운영 시간·무료 여부를 채운다.
"""

import re
from dataclasses import dataclass
from datetime import date

_CULTCODE = re.compile(r"[?&]cultcode=(\d+)")
_SPACES = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class CultureEvent:
    cultcode: str
    title: str
    category: str | None
    district: str | None
    place: str | None
    target: str | None
    fee: str | None
    is_free: bool | None
    hours: str | None
    period_text: str | None
    starts_on: date | None
    ends_on: date | None
    lat: float | None
    lng: float | None
    org_url: str | None
    image_url: str | None


def cultcode(url: str | None) -> str | None:
    match = _CULTCODE.search(url or "")
    return match.group(1) if match else None


def _text(value: object) -> str | None:
    text = _SPACES.sub(" ", str(value or "")).strip()
    return text or None


def _date(value: object) -> date | None:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _number(value: object) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _coordinates(lat: float | None, lng: float | None) -> tuple[float | None, float | None]:
    """일부 행은 위도·경도가 뒤바뀌어 온다. 한국 범위를 벗어나면 버린다."""

    def korean(a, b):
        return a is not None and b is not None and 33 <= a <= 39 and 124 <= b <= 132

    if korean(lat, lng):
        return lat, lng
    if korean(lng, lat):
        return lng, lat
    return None, None


def map_event(row: dict) -> CultureEvent | None:
    code = cultcode(row.get("HMPG_ADDR"))
    title = _text(row.get("TITLE"))
    if not code or not title:
        return None
    free = _text(row.get("IS_FREE"))
    lat, lng = _coordinates(_number(row.get("LAT")), _number(row.get("LOT")))
    return CultureEvent(
        cultcode=code,
        title=title,
        category=_text(row.get("CODENAME")),
        district=_text(row.get("GUNAME")),
        place=_text(row.get("PLACE")),
        target=_text(row.get("USE_TRGT")),
        fee=_text(row.get("USE_FEE")),
        is_free=True if free == "무료" else False if free == "유료" else None,
        hours=_text(row.get("PRO_TIME")),
        period_text=_text(row.get("DATE")),
        starts_on=_date(row.get("STRTDATE")),
        ends_on=_date(row.get("END_DATE")),
        lat=lat,
        lng=lng,
        org_url=_text(row.get("ORG_LINK")),
        image_url=_text(row.get("MAIN_IMG")),
    )
