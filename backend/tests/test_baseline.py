from datetime import UTC, datetime

import httpx
import pytest

from backend.domain.holidays import is_holiday
from backend.domain.time import KST
from backend.repositories.baseline import BaselineRepository
from backend.services import baseline
from backend.tests.conftest import TEST_DSN, requires_db

WEEKDAY = datetime(2026, 12, 16, 14, 5, tzinfo=KST)  # 수요일, 공휴일 아님


def row(low, high, *, median=10_000, p25=9_500, p75=10_500, weeks=6):
    return {
        "ppltn_min": low,
        "ppltn_max": high,
        "baseline_median_ppltn": median,
        "baseline_p25_ppltn": p25,
        "baseline_p75_ppltn": p75,
        "baseline_weeks": weeks,
        "baseline_avg_level": 2.25,
    }


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [
        (7_000, 7_900, "quieter"),  # 범위 위쪽도 평소의 80% 미만
        (7_000, 8_000, "similar"),  # 범위가 한 칸 내려가 정확히 80%인 경우
        (7_500, 8_500, "similar"),  # 위쪽이 80%를 넘으면 한산으로 단정하지 않는다
        (12_100, 13_000, "busier"),
        (12_000, 13_000, "similar"),
        (11_500, 12_500, "similar"),
    ],
)
def test_relative_uses_the_conservative_side_of_the_range(low, high, expected):
    result = baseline.compare(row(low, high), WEEKDAY, available=True)

    assert result.relative == expected
    assert result.median_ppltn == 10_000
    assert result.sample_count == 6
    assert result.avg_level == 2.25


@pytest.mark.parametrize(
    ("low", "high", "median", "expected"),
    [
        (300, 800, 1_250, "similar"),  # 평소보다 450명 적을 뿐이다
        (50, 100, 150, "similar"),
        (500, 2_000, 4_000, "quieter"),
        (2_000, 2_500, 1_600, "similar"),  # 평소보다 400명 많을 뿐이다
        (2_000, 2_500, 1_400, "busier"),
    ],
)
def test_small_places_need_a_real_difference(low, high, median, expected):
    values = row(low, high, median=median, p25=median, p75=median)

    assert baseline.compare(values, WEEKDAY, available=True).relative == expected


@pytest.mark.parametrize(
    ("values", "observed_at", "available"),
    [
        (row(1, 2, weeks=3), WEEKDAY, True),  # 유효한 주가 4개 미만
        (row(1, 2, p25=5_000, p75=10_500), WEEKDAY, True),  # 주마다 값이 크게 갈린다
        (row(1, 2), datetime(2026, 12, 25, 14, tzinfo=KST), True),  # 성탄절
        (row(1, 2), WEEKDAY, False),  # 관측이 120분을 넘었다
        (row(None, None), WEEKDAY, True),
        ({"ppltn_min": 1, "ppltn_max": 2}, WEEKDAY, True),  # 기준선 없음
    ],
)
def test_comparison_is_withheld_when_the_usual_is_unreliable(values, observed_at, available):
    assert baseline.compare(values, observed_at, available=available) is None


def test_holiday_calendar_covers_substitute_days():
    assert is_holiday(datetime(2026, 10, 5).date())  # 개천절 대체
    assert is_holiday(datetime(2027, 2, 9).date())  # 설날 대체
    assert not is_holiday(datetime(2026, 9, 28).date())  # 토요일과 겹친 추석은 대체하지 않는다


def _snapshot(connection, place_id, observed_at, mid, *, kind="light", collected_at=None):
    connection.execute(
        """INSERT INTO crowd_now.place_snapshots
             (place_id, observed_at, collected_at, kind, crowd_level, ppltn_min, ppltn_max)
           VALUES (%s, %s, %s, %s, 1, %s, %s)""",
        (place_id, observed_at, collected_at or observed_at, kind, mid - 50, mid + 50),
    )


@requires_db
def test_recompute_uses_weekly_medians_without_holidays_or_duplicates(seeded_place, clean_database):
    now = datetime(2026, 10, 16, 10, tzinfo=KST)  # 금요일. 직전 8주의 금요일 중 2번이 공휴일이다.
    weekly = {
        (8, 21): (1000, 1100, 1200),
        (8, 28): (900, 1000, 1100),
        (9, 4): (1200, 1300, 1400),
        (9, 11): (1000, 1200, 1400),
        (9, 18): (5000, 5000),  # 관측이 3건 미만인 주는 대표값이 없다
        (9, 25): (9000, 9000, 9000),  # 추석
        (10, 2): (800, 900, 1000),
        (10, 9): (9000, 9000, 9000),  # 한글날
    }
    with clean_database.connection() as connection:
        for (month, day), values in weekly.items():
            for index, mid in enumerate(values):
                _snapshot(
                    connection, seeded_place, datetime(2026, month, day, 14, index * 10, tzinfo=KST), mid
                )
        # 같은 관측 시각의 light·full은 하나로 친다. 8월 21일 14:10은 1100이어야 한다.
        connection.execute(
            """UPDATE crowd_now.place_snapshots SET ppltn_min = 4950, ppltn_max = 5050
               WHERE observed_at = %s""",
            (datetime(2026, 8, 21, 14, 10, tzinfo=KST),),
        )
        _snapshot(
            connection,
            seeded_place,
            datetime(2026, 8, 21, 14, 10, tzinfo=KST),
            1100,
            kind="full",
            collected_at=datetime(2026, 8, 21, 14, 40, tzinfo=KST),
        )
        _snapshot(connection, seeded_place, datetime(2026, 10, 16, 9, tzinfo=KST), 50_000)  # 오늘은 제외
        connection.execute(
            """INSERT INTO crowd_now.place_hourly_baseline (place_id, dow, hour, sample_count)
               VALUES (%s, 0, 0, 1)""",
            (seeded_place,),
        )
        connection.commit()

    assert BaselineRepository(clean_database).recompute(now) == 1

    with clean_database.connection() as connection:
        stored = connection.execute("SELECT * FROM crowd_now.place_hourly_baseline").fetchall()
    assert len(stored) == 1
    assert (stored[0]["dow"], stored[0]["hour"]) == (4, 14)
    assert stored[0]["median_ppltn"] == 1100
    assert (stored[0]["p25_ppltn"], stored[0]["p75_ppltn"]) == (1000, 1200)
    assert stored[0]["sample_count"] == 5
    assert float(stored[0]["avg_level"]) == 1.0


@requires_db
async def test_list_and_detail_show_the_usual_for_the_observed_hour(
    seeded_place, clean_database, monkeypatch
):
    from backend.main import create_app
    from backend.repositories.snapshots import SnapshotRepository
    from backend.tests.test_api import observation, settings

    monkeypatch.setattr(baseline, "is_holiday", lambda day: False)
    moment = datetime.now(UTC).replace(second=0, microsecond=0)
    local = moment.astimezone(KST)
    SnapshotRepository(clean_database).save(seeded_place, "light", observation(moment), collected_at=moment)
    with clean_database.connection() as connection:
        connection.execute(
            """INSERT INTO crowd_now.place_hourly_baseline
                 (place_id, dow, hour, avg_level, median_ppltn, p25_ppltn, p75_ppltn, sample_count)
               VALUES (%s, %s, %s, 2.5, 5000, 4800, 5200, 7)""",
            (seeded_place, local.weekday(), local.hour),
        )
        connection.commit()

    app = create_app(settings(database_url=TEST_DSN))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        listing = (await client.get("/api/v1/regions/seoul/places")).json()
        detail = (await client.get(f"/api/v1/places/{seeded_place}")).json()

    expected = {"avg_level": 2.5, "median_ppltn": 5000, "relative": "quieter", "sample_count": 7}
    assert listing["items"][0]["baseline"] == expected
    assert detail["baseline"] == expected
