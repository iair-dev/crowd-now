"""API 엔드포인트 테스트.

health·config는 DB 없이 돌고, 데이터 엔드포인트는 TEST_DATABASE_URL이 있을 때
실제 PostgreSQL에 시드와 스냅샷을 넣고 검증한다.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from backend.config import Settings
from backend.domain.models import EventItem, Forecast, PlaceObservation
from backend.main import create_app
from backend.repositories.snapshots import SnapshotRepository
from backend.tests.conftest import TEST_DSN, requires_db


def settings(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "kakao_map_app_key": "public-key",
        "seoul_light_interval_min": "30,30,30",
    }
    values.update(overrides)
    return Settings(**values)


async def call(app, path, **kwargs):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get(path, **kwargs)


async def test_config_exposes_runtime_values():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings())), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/config")

    assert response.status_code == 200
    assert response.json()["map"] == {"provider": "kakao", "app_key": "public-key"}
    assert response.headers["cache-control"] == "no-store"


async def test_health_reports_down_without_database():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings())), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/health")

    payload = response.json()
    assert response.status_code == 200
    assert payload["db"] == "down"
    assert payload["providers"]["seoul_citydata"]["mode"] == "sample"


async def test_unknown_api_path_returns_error_body():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings())), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_admin_is_hidden_without_secret():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings())), base_url="http://test"
    ) as client:
        response = await client.post("/api/v1/admin/collect", json={"kind": "light", "limit": 1})

    assert response.status_code == 404


async def test_admin_rejects_wrong_token():
    app = create_app(settings(admin_secret="topsecret"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/admin/collect",
            json={"kind": "light", "limit": 1},
            headers={"authorization": "Bearer wrong"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.fixture
def api_app(clean_database, seeded_place):
    app = create_app(settings(database_url=TEST_DSN))
    return app, seeded_place


def observation(observed_at, *, level=2, label="보통", detail=False, events=(), forecasts=()):
    return PlaceObservation(
        observed_at=observed_at,
        crowd_level=level,
        crowd_label=label,
        crowd_message="지금은 보통입니다",
        ppltn_min=1000,
        ppltn_max=1500,
        demographics={"male_rate": 48.0, "female_rate": 52.0, "age_rates": {"20": 30.0}},
        weather={"temp": 21.5, "sensible_temp": 20.8, "hourly": []} if detail else None,
        air={"pm10": 20.0, "pm10_level": "좋음"} if detail else None,
        traffic={"level": 2, "label": "서행"} if detail else None,
        parking={"realtime_count": 1, "total_capacity": 100, "total_occupied": 40, "lots": []}
        if detail
        else None,
        transit={"subway": [], "bus": []} if detail else None,
        bike={"total_parked": 5, "stations": []} if detail else None,
        forecasts=list(forecasts),
        events=list(events),
    )


@requires_db
async def test_places_list_returns_latest_and_supports_conditional_request(api_app):
    app, place_id = api_app
    moment = datetime.now(UTC).replace(second=0, microsecond=0)
    from backend.db import Database

    database = Database(TEST_DSN, min_size=1, max_size=2)
    database.open()
    SnapshotRepository(database).save(place_id, "light", observation(moment), collected_at=moment)
    database.close()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get("/api/v1/regions/seoul/places")
        again = await client.get(
            "/api/v1/regions/seoul/places", headers={"if-none-match": first.headers["etag"]}
        )

    payload = first.json()
    assert first.status_code == 200
    assert payload["total"] == 1
    item = payload["items"][0]
    assert item["crowd"]["label"] == "보통"
    assert item["freshness"]["status"] == "fresh"
    assert again.status_code == 304


@requires_db
async def test_place_detail_and_history(api_app):
    app, place_id = api_app
    moment = datetime.now(UTC).replace(second=0, microsecond=0)
    from backend.db import Database

    database = Database(TEST_DSN, min_size=1, max_size=2)
    database.open()
    repository = SnapshotRepository(database)
    repository.save(
        place_id,
        "full",
        observation(
            moment - timedelta(minutes=10),
            detail=True,
            forecasts=[Forecast(moment + timedelta(hours=1), 3, "약간 붐빔", 2000, 2500)],
            events=[EventItem("key-1", "광화문 행사", venue="광장")],
        ),
        collected_at=moment - timedelta(minutes=10),
    )
    # 실제 light 응답에도 예측이 함께 오므로 같은 예측을 다시 넣는다.
    repository.save(
        place_id,
        "light",
        observation(
            moment,
            level=1,
            label="여유",
            forecasts=[Forecast(moment + timedelta(hours=1), 3, "약간 붐빔", 2000, 2500)],
        ),
        collected_at=moment,
    )
    database.close()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        detail = await client.get(f"/api/v1/places/{place_id}")
        history = await client.get(f"/api/v1/places/{place_id}/history?hours=24")
        missing = await client.get("/api/v1/places/999999")

    payload = detail.json()
    assert detail.status_code == 200
    assert payload["crowd"]["label"] == "여유"
    assert payload["weather"]["temp"] == 21.5
    assert payload["parking"]["total_capacity"] == 100
    assert len(payload["forecasts"]) == 1
    assert payload["events"][0]["name"] == "광화문 행사"
    assert payload["attribution"]
    assert len(history.json()["points"]) == 2
    assert missing.status_code == 404


@requires_db
async def test_rankings_and_filters(api_app):
    app, place_id = api_app
    moment = datetime.now(UTC).replace(second=0, microsecond=0)
    from backend.db import Database

    database = Database(TEST_DSN, min_size=1, max_size=2)
    database.open()
    SnapshotRepository(database).save(
        place_id, "light", observation(moment, level=1, label="여유"), collected_at=moment
    )
    database.close()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        ranking = await client.get("/api/v1/regions/seoul/rankings?kind=least_crowded")
        filtered = await client.get("/api/v1/regions/seoul/places?crowd_level=4")
        by_category = await client.get("/api/v1/regions/seoul/places?category=heritage")
        bad_sort = await client.get("/api/v1/regions/seoul/places?sort=nope")
        unknown_region = await client.get("/api/v1/regions/busan/places")
        regions = await client.get("/api/v1/regions")

    assert ranking.json()["items"][0]["crowd"]["level"] == 1
    assert filtered.json()["total"] == 0
    assert by_category.json()["total"] == 1
    assert bad_sort.status_code == 400
    assert unknown_region.status_code == 404
    assert regions.json()["items"][0]["place_count"] == 1


@requires_db
async def test_arrival_filter_and_event_batches_agree_with_detail(api_app, clean_database):
    app, place_id = api_app
    moment = datetime.now(UTC)
    arrival = moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    repository = SnapshotRepository(clean_database)
    repository.save(
        place_id,
        "full",
        observation(
            moment - timedelta(minutes=10),
            detail=True,
            events=[EventItem("event", "행사")],
        ),
        collected_at=moment - timedelta(minutes=10),
    )
    repository.save(
        place_id,
        "light",
        observation(
            moment,
            level=1,
            label="여유",
            forecasts=[Forecast(arrival, 4, "붐빔", None, None)],
        ),
        collected_at=moment,
    )
    places = "/api/v1/regions/seoul/places"
    chosen = await call(app, places, params={"crowd_level": 4, "forecast_at": arrival.isoformat()})
    item = chosen.json()["items"][0]
    assert item["crowd"]["level"] == 1
    assert item["forecast"]["level"] == 4
    assert item["summary"]["temp"] == 21.5
    assert item["summary"]["event_count"] == 1
    assert (await call(app, places, params={"crowd_level": 4})).json()["total"] == 0
    invalid = await call(app, places, params={"forecast_at": (moment - timedelta(hours=1)).isoformat()})
    assert invalid.status_code == 400

    repository.save(
        place_id,
        "full",
        replace(observation(moment - timedelta(minutes=7), detail=True), events_available=False),
        collected_at=moment,
    )
    assert (await call(app, places)).json()["items"][0]["summary"]["event_count"] == 1

    repository.save(
        place_id,
        "full",
        observation(moment - timedelta(minutes=5), detail=True),
        collected_at=moment + timedelta(seconds=1),
    )
    listing = (await call(app, places)).json()["items"][0]
    detail = (await call(app, f"/api/v1/places/{place_id}")).json()
    ranking = (await call(app, "/api/v1/regions/seoul/rankings?kind=with_events")).json()
    assert listing["summary"]["event_count"] == 0
    assert listing["summary"]["events_confirmed"]
    assert detail["events"] == []
    assert detail["forecasts"][0]["level"] == 4
    assert ranking["items"] == []


def add_test_place(database, name):
    with database.connection() as conn:
        return conn.execute(
            """INSERT INTO crowd_now.places (region_code, external_code, name, category, lat, lng)
               VALUES ('seoul', %s, %s, 'park', 37.55, 127.04) RETURNING id""",
            (name, name),
        ).fetchone()["id"]


@requires_db
async def test_pinned_place_order_and_forecasts_survive_search(api_app, clean_database):
    app, first = api_app
    second = add_test_place(clean_database, "서울숲공원")
    third = add_test_place(clean_database, "남산공원")
    moment = datetime.now(UTC)
    arrival = moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    repository = SnapshotRepository(clean_database)
    for place_id, level in [(first, 4), (second, 1)]:
        repository.save(
            place_id,
            "light",
            observation(
                moment,
                forecasts=[Forecast(arrival, level, None, None, None)],
            ),
            collected_at=moment,
        )
    path = "/api/v1/regions/seoul/places"
    order = [first, third, second]
    filters = {"q": "서울숲", "crowd_level": 1, "compare": ",".join(map(str, order))}
    arrived = (await call(app, path, params={**filters, "forecast_at": arrival.isoformat()})).json()
    assert [item["id"] for item in arrived["items"]] == [second]
    assert [item["id"] for item in arrived["comparison"]] == order
    assert [item["forecast"]["level"] if item["forecast"] else None for item in arrived["comparison"]] == [
        4,
        None,
        1,
    ]
    assert (await call(app, path, params={"compare": "1,2,3,4"})).status_code == 400


@requires_db
async def test_explore_events_follow_seoul_calendar_and_preserve_sessions(
    api_app, clean_database, monkeypatch
):
    app, first = api_app
    second = add_test_place(clean_database, "서울숲공원")
    # UTC는 금요일이지만 서울은 토요일이다.
    moment = datetime(2026, 12, 18, 15, 10, tzinfo=UTC)
    saturday = moment.date() + timedelta(days=1)
    sunday = saturday + timedelta(days=1)
    monday = sunday + timedelta(days=1)
    monkeypatch.setattr("backend.api.routers.regions.now", lambda: moment)
    monkeypatch.setattr("backend.api.routers.places.now", lambda: moment)
    url = "https://example.org/exhibition?id=1"
    opening = EventItem(
        "opening",
        "토요일 전시",
        starts_on=saturday,
        ends_on=sunday,
        venue="전시장",
        lat=37.55,
        lng=127.04,
        is_free=True,
        url=url,
    )
    repository = SnapshotRepository(clean_database)
    repository.save(
        first,
        "full",
        observation(
            moment,
            events=[
                opening,
                replace(opening, external_key="opening2", url="https://example.org/exhibition?id=2"),
                replace(
                    opening, external_key="tomorrow", name="일요일 전시", starts_on=sunday, ends_on=monday
                ),
                EventItem("undated", "날짜 미정", is_free=True),
            ],
        ),
        collected_at=moment,
    )
    repository.save(second, "full", observation(moment, events=[opening]), collected_at=moment)

    response = await call(app, "/api/v1/regions/seoul/events")
    assert response.status_code == 200
    data = response.json()
    assert data["today"] == str(saturday)
    assert data["weekend_end"] == str(sunday)
    for key in ("starting_today", "ending_this_weekend", "free_today"):
        items = {event["external_key"]: event["place_id"] for event in data[key]}
        assert items == {"opening": second, "opening2": first}
    detail = (await call(app, f"/api/v1/places/{second}")).json()
    assert detail["events"][0]["external_key"] == "opening"


async def test_unknown_api_path_is_json_even_when_frontend_is_built(tmp_path, monkeypatch):
    """화면 빌드가 있으면 catch-all이 HTML을 돌려주려 한다. API 경로는 예외로 둔다."""
    from backend import main

    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(main, "DIST", dist)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.create_app(settings())), base_url="http://test"
    ) as client:
        api = await client.get("/api/v1/nope")
        page = await client.get("/rankings")

    assert api.status_code == 404
    assert api.json()["error"]["code"] == "not_found"
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
