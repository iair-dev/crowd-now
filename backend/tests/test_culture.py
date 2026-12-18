from datetime import UTC, date, datetime, timedelta

import pytest

from backend.domain.models import EventItem
from backend.providers.seoul.culture import map_event
from backend.repositories.culture import CultureRepository
from backend.scheduling.culture import CultureSync
from backend.tests.conftest import requires_db

DETAIL = "https://culture.seoul.go.kr/culture/culture/cultureEvent/view.do?cultcode={}&menuNo=200009"


def raw(code="160353", **overrides):
    value = {
        "CODENAME": "전시/미술",
        "GUNAME": "중구",
        "TITLE": "[충무아트센터] 타이타닉 :  100년의 침묵을 깨우다",
        "DATE": "2026-12-18~2027-04-11",
        "PLACE": "충무아트센터 갤러리",
        "USE_TRGT": "누구나",
        "USE_FEE": "성인 30,000원, 청소년/어린이 24,000원 ",
        "IS_FREE": "유료",
        "PRO_TIME": "매주 화-일 10:30~18:30 ※매주 월요일 휴관",
        "STRTDATE": "2026-12-18 00:00:00.0",
        "END_DATE": "2027-04-11 00:00:00.0",
        "LAT": "37.5659409687669",
        "LOT": "127.014790889728",
        "ORG_LINK": "https://www.caci.or.kr/product/performance/2561",
        "MAIN_IMG": "https://culture.seoul.go.kr/cmmn/file/getImage.do?atchFileId=1",
        "HMPG_ADDR": DETAIL.format(code),
    }
    value.update(overrides)
    return value


def test_maps_fee_hours_and_free_flag():
    event = map_event(raw())

    assert event.cultcode == "160353"
    assert event.title == "[충무아트센터] 타이타닉 : 100년의 침묵을 깨우다"
    assert event.fee == "성인 30,000원, 청소년/어린이 24,000원"
    assert event.is_free is False
    assert event.hours.startswith("매주 화-일 10:30~18:30")
    assert (event.starts_on, event.ends_on) == (date(2026, 12, 18), date(2027, 4, 11))
    assert (event.lat, event.lng) == (37.5659409687669, 127.014790889728)


def test_swapped_or_invalid_coordinates_and_missing_link():
    swapped = map_event(raw(LAT="127.01", LOT="37.56"))
    assert (swapped.lat, swapped.lng) == (37.56, 127.01)
    invalid = map_event(raw(LAT="0", LOT=""))
    assert (invalid.lat, invalid.lng) == (None, None)
    assert map_event(raw(IS_FREE="무료", USE_FEE="")).is_free is True
    assert map_event(raw(IS_FREE="")).is_free is None
    assert map_event(raw(HMPG_ADDR="https://example.org")) is None


class Client:
    def __init__(self, pages, error=None):
        self.pages = pages
        self.error = error
        self.calls = []

    async def fetch_culture_events(self, start, end):
        self.calls.append((start, end))
        if self.error:
            raise self.error
        index = (start - 1) // (end - start + 1)
        return {"culturalEventInfo": {"row": self.pages[index]}} if index < len(self.pages) else {}


class Repository:
    def __init__(self):
        self.saved = None

    def replace(self, events, fetched_at):
        self.saved = events
        return len(events)


NOW = datetime(2026, 12, 18, 3, tzinfo=UTC)


async def test_sync_pages_until_a_short_page_and_keeps_current_events():
    pages = [
        [raw("1"), raw("2", END_DATE="2026-12-17 00:00:00.0")],  # 어제 끝난 행사는 버린다
        [raw("3", END_DATE="2026-12-18 00:00:00.0")],
    ]
    client, repository = Client(pages), Repository()
    sync = CultureSync(client, repository, interval=timedelta(hours=6), page_size=2)

    assert await sync.run_due(NOW) == 2
    assert [event.cultcode for event in repository.saved] == ["1", "3"]
    assert client.calls == [(1, 2), (3, 4)]
    assert await sync.run_due(NOW + timedelta(hours=5)) is None
    assert await sync.run_due(NOW + timedelta(hours=6)) == 2


async def test_failed_sync_keeps_previous_rows_and_retries_later():
    client, repository = Client([], error=RuntimeError("timeout")), Repository()
    sync = CultureSync(client, repository, interval=timedelta(hours=6))

    with pytest.raises(RuntimeError):
        await sync.run_due(NOW)
    assert repository.saved is None
    assert await sync.run_due(NOW + timedelta(minutes=10)) is None
    with pytest.raises(RuntimeError):
        await sync.run_due(NOW + timedelta(minutes=30))


async def test_disabled_sync_never_calls():
    client = Client([[raw()]])
    sync = CultureSync(client, Repository(), interval=timedelta(0))

    assert await sync.run_due(NOW) is None
    assert client.calls == []


@requires_db
async def test_events_borrow_fee_hours_and_free_flag_from_culture_info(
    seeded_place, clean_database, monkeypatch
):
    from backend.main import create_app
    from backend.repositories.snapshots import SnapshotRepository
    from backend.tests.conftest import TEST_DSN
    from backend.tests.test_api import call, observation, settings

    moment = datetime(2026, 12, 18, 3, 10, tzinfo=UTC)
    monkeypatch.setattr("backend.api.routers.regions.now", lambda: moment)
    monkeypatch.setattr("backend.api.routers.places.now", lambda: moment)
    today = date(2026, 12, 18)
    market = EventItem(
        "market",
        "2026 광화문마켓",
        starts_on=today,
        ends_on=today + timedelta(days=10),
        venue="광화문광장",
        url=DETAIL.format("160504"),
    )
    paid = EventItem(
        "paid", "유료 공연", starts_on=today, ends_on=today, is_free=False, url=DETAIL.format("7")
    )
    SnapshotRepository(clean_database).save(
        seeded_place, "full", observation(moment, events=[market, paid]), collected_at=moment
    )
    CultureRepository(clean_database).replace(
        [
            map_event(raw("160504", IS_FREE="무료", USE_FEE="", PRO_TIME="(일-목) 17:30~22:00")),
            map_event(raw("7", IS_FREE="무료")),  # 도시데이터가 확인한 값이 우선이다
        ],
        moment,
    )

    app = create_app(settings(database_url=TEST_DSN))
    detail = (await call(app, f"/api/v1/places/{seeded_place}")).json()
    explore = (await call(app, "/api/v1/regions/seoul/events")).json()

    events = {event["external_key"]: event for event in detail["events"]}
    assert events["market"]["is_free"] is True
    assert events["market"]["hours"] == "(일-목) 17:30~22:00"
    assert events["market"]["fee"] is None
    assert events["market"]["category"] == "전시/미술"
    assert events["paid"]["is_free"] is False
    assert events["paid"]["fee"].startswith("성인 30,000원")
    assert [event["external_key"] for event in explore["free_today"]] == ["market"]
