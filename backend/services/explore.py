"""서울 날짜와 행사 기간을 기준으로 둘러보기 목록을 구성한다."""

import re
import unicodedata
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from backend.api.schemas import ExploreEvent, ExploreEvents
from backend.domain.time import KST


def _normalize(value: str | None) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value or "").casefold())


def _detail_url(value: str | None) -> str:
    if not value:
        return ""
    try:
        url = urlsplit(value.strip())
    except ValueError:
        return ""
    if url.scheme in {"http", "https"} and url.netloc and (url.path.strip("/") or url.query):
        return url._replace(scheme="https", netloc=url.netloc.lower()).geturl()
    return ""


def _venue_distance(row: dict) -> float:
    lat, lng = row["lat"], row["lng"]
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return float("inf")
    return (row["place_lat"] - lat) ** 2 + (row["place_lng"] - lng) ** 2


def _unique_events(rows: list[dict]) -> list[ExploreEvent]:
    sources_by_event: dict[tuple, set[str]] = {}
    events = []
    # 여러 장소에 있으면 행사 좌표에 가장 가까운 장소의 상세로 연결한다.
    rows = sorted(
        rows, key=lambda row: (_venue_distance(row), -row["last_seen_at"].timestamp(), row["place_id"])
    )
    for row in rows:
        schedule = (
            row["starts_on"],
            row["ends_on"],
            _normalize(row["period_text"]),
            _normalize(row["venue"]),
        )
        name = (_normalize(row["name"]), schedule)
        url = _detail_url(row["url"])
        sources = sources_by_event.setdefault(name, set())
        # 일부 원문 URL은 공연장 홈페이지를 가리킨다. 일정과 이름도 함께 확인한다.
        if not sources or (url and "" not in sources and url not in sources):
            events.append(ExploreEvent(**row))
            sources.add(url)
    return events


def build_explore_events(rows: list[dict], now: datetime) -> ExploreEvents:
    today = now.astimezone(KST).date()
    saturday = today + timedelta(days=5 - today.weekday())
    sunday = saturday + timedelta(days=1)
    valid = [
        row for row in rows if not (row["starts_on"] and row["ends_on"] and row["starts_on"] > row["ends_on"])
    ]
    starting = _unique_events([row for row in valid if row["starts_on"] == today])
    ending = _unique_events(
        [row for row in valid if row["ends_on"] and max(today, saturday) <= row["ends_on"] <= sunday]
    )
    free = _unique_events(
        [
            row
            for row in valid
            if row["is_free"] is True
            and row["starts_on"]
            and row["ends_on"]
            and row["starts_on"] <= today <= row["ends_on"]
        ]
    )
    return ExploreEvents(
        today=today,
        weekend_start=saturday,
        weekend_end=sunday,
        starting_today=sorted(starting, key=lambda event: (event.name, event.place_id)),
        ending_this_weekend=sorted(ending, key=lambda event: (event.ends_on, event.name, event.place_id)),
        free_today=sorted(free, key=lambda event: (event.ends_on, event.name, event.place_id)),
    )
