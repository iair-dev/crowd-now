"""실제 PostgreSQL에서 스냅샷 저장 트랜잭션을 검증한다.

`place_latest`의 UPSERT는 관측 시각 역행과 light/full 우선순위를 SQL에서 판단하므로
가짜 커넥션으로는 검증되지 않는다. 이 파일은 TEST_DATABASE_URL이 있을 때만 실행된다.
"""

from datetime import UTC, datetime, timedelta

from backend.domain.models import EventItem, Forecast, PlaceObservation
from backend.repositories.snapshots import SnapshotRepository
from backend.tests.conftest import requires_db

BASE = datetime(2026, 9, 21, 1, 0, tzinfo=UTC)


def observation(observed_at, *, level=2, label="보통", with_detail=False, events=(), forecasts=()):
    return PlaceObservation(
        observed_at=observed_at,
        crowd_level=level,
        crowd_label=label,
        crowd_message="메시지",
        ppltn_min=level * 1000,
        ppltn_max=level * 1000 + 500,
        weather={"temp": 21.5, "sensible_temp": 20.9} if with_detail else None,
        air={"pm10_level": "좋음"} if with_detail else None,
        traffic={"level": 2} if with_detail else None,
        parking={"realtime_count": 1, "total_capacity": 100, "total_occupied": 30} if with_detail else None,
        forecasts=list(forecasts),
        events=list(events),
    )


def latest_row(database, place_id):
    with database.connection() as connection:
        return connection.execute(
            "SELECT * FROM crowd_now.place_latest WHERE place_id = %s", (place_id,)
        ).fetchone()


def count(database, table, place_id):
    with database.connection() as connection:
        return connection.execute(
            f"SELECT count(*)::int AS value FROM crowd_now.{table} WHERE place_id = %s", (place_id,)
        ).fetchone()["value"]


@requires_db
def test_light_save_creates_snapshot_and_latest(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)

    result = repository.save(seeded_place, "light", observation(BASE), collected_at=BASE)

    assert result.inserted is True
    row = latest_row(clean_database, seeded_place)
    assert row["crowd_label"] == "보통"
    assert row["observed_at"] == BASE
    assert row["full_snapshot_id"] is None
    assert row["summary"] == {
        "temp": None,
        "sensible_temp": None,
        "pm10_level": None,
        "traffic_level": None,
        "parking_free": None,
        "event_count": 0,
    }


@requires_db
def test_same_observed_at_does_not_duplicate_and_only_touches_collected_at(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    repository.save(seeded_place, "light", observation(BASE), collected_at=BASE)
    later = BASE + timedelta(minutes=5)

    result = repository.save(seeded_place, "light", observation(BASE), collected_at=later)

    assert result.inserted is False
    assert count(clean_database, "place_snapshots", seeded_place) == 1
    row = latest_row(clean_database, seeded_place)
    assert row["collected_at"] == later
    assert row["observed_at"] == BASE


@requires_db
def test_full_save_sets_full_snapshot_and_summary(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    repository.save(seeded_place, "light", observation(BASE), collected_at=BASE)
    newer = BASE + timedelta(minutes=5)

    repository.save(
        seeded_place,
        "full",
        observation(newer, level=3, label="약간 붐빔", with_detail=True),
        collected_at=newer,
    )

    row = latest_row(clean_database, seeded_place)
    assert row["crowd_label"] == "약간 붐빔"
    assert row["observed_at"] == newer
    assert row["full_snapshot_id"] == row["snapshot_id"]
    assert row["summary"]["temp"] == 21.5
    assert row["summary"]["parking_free"] == 70


@requires_db
def test_older_observation_does_not_move_latest_backwards(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    newer = BASE + timedelta(minutes=10)
    repository.save(seeded_place, "light", observation(newer, level=4, label="붐빔"), collected_at=newer)

    repository.save(seeded_place, "light", observation(BASE, level=1, label="여유"), collected_at=newer)

    row = latest_row(clean_database, seeded_place)
    assert row["crowd_label"] == "붐빔"
    assert row["observed_at"] == newer
    assert count(clean_database, "place_snapshots", seeded_place) == 2


@requires_db
def test_full_keeps_detail_reference_when_newer_light_arrives(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    repository.save(seeded_place, "full", observation(BASE, with_detail=True), collected_at=BASE)
    full_id = latest_row(clean_database, seeded_place)["full_snapshot_id"]
    newer = BASE + timedelta(minutes=5)

    repository.save(seeded_place, "light", observation(newer, level=1, label="여유"), collected_at=newer)

    row = latest_row(clean_database, seeded_place)
    assert row["crowd_label"] == "여유"
    assert row["observed_at"] == newer
    assert row["full_snapshot_id"] == full_id
    assert row["snapshot_id"] != full_id
    assert row["summary"]["temp"] == 21.5


@requires_db
def test_forecasts_are_replaced_and_events_are_upserted(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    first = [Forecast(BASE + timedelta(hours=n), 2, "보통", 100, 200) for n in range(1, 4)]
    repository.save(
        seeded_place,
        "full",
        observation(BASE, forecasts=first, events=[EventItem("key-1", "행사 A", venue="광장")]),
        collected_at=BASE,
    )
    newer = BASE + timedelta(minutes=5)
    second = [Forecast(BASE + timedelta(hours=9), 4, "붐빔", 900, 1000)]

    repository.save(
        seeded_place,
        "full",
        observation(
            newer,
            forecasts=second,
            events=[EventItem("key-1", "행사 A 수정", venue="광장"), EventItem("key-2", "행사 B")],
        ),
        collected_at=newer,
    )

    assert count(clean_database, "place_forecasts", seeded_place) == 1
    assert count(clean_database, "place_forecast_history", seeded_place) == 4
    assert count(clean_database, "events", seeded_place) == 2
    with clean_database.connection() as connection:
        event = connection.execute(
            "SELECT name, first_seen_at, last_seen_at FROM crowd_now.events WHERE external_key = 'key-1'"
        ).fetchone()
    assert event["name"] == "행사 A 수정"
    assert event["first_seen_at"] == BASE
    assert event["last_seen_at"] == newer


@requires_db
def test_full_with_older_crowd_updates_full_data_only(clean_database, seeded_place):
    repository = SnapshotRepository(clean_database)
    middle = BASE + timedelta(minutes=5)
    newest = BASE + timedelta(minutes=10)
    point = Forecast(BASE + timedelta(hours=1), 4, "붐빔", 100, 200)
    repository.save(seeded_place, "light", observation(newest, forecasts=[point]), collected_at=newest)
    repository.save(seeded_place, "full", observation(middle, with_detail=True), collected_at=newest)
    repository.save(seeded_place, "full", observation(BASE), collected_at=newest)
    row = latest_row(clean_database, seeded_place)
    assert row["observed_at"] == newest
    assert row["summary"]["temp"] == 21.5
    assert count(clean_database, "place_forecasts", seeded_place) == 1
