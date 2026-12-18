from datetime import datetime, timedelta

from backend.domain.time import KST
from backend.repositories.forecast_history import ForecastHistoryRepository
from backend.services.forecast_report import format_table, summarize
from backend.tests.conftest import requires_db


def _row(lead, actual, forecast, persisted):
    return {
        "lead_minutes": lead,
        "actual_level": actual,
        "forecast_level": forecast,
        "persisted_level": persisted,
    }


def test_summary_compares_forecast_and_persistence_on_the_same_samples():
    rows = [
        _row(30, 1, 1, 1),
        _row(30, 3, 1, 2),
        _row(30, 2, 2, 1),
        _row(30, 2, None, 2),  # 예보 누락: 일치율 표본에서 빠진다
        _row(30, None, 1, 1),  # 관측 누락
        _row(60, 4, 4, 4),
    ]

    thirty, sixty = summarize(rows, [30, 60])

    assert (thirty.targets, thirty.observed, thirty.paired) == (5, 4, 3)
    assert thirty.observation_missing_rate == 1 / 5
    assert thirty.forecast_missing_rate == 1 / 4
    assert thirty.persisted_missing_rate == 0
    assert thirty.forecast_accuracy == 2 / 3
    assert thirty.persisted_accuracy == 1 / 3
    assert (thirty.forecast_calm_busy, thirty.forecast_calm) == (1, 2)
    assert (thirty.persisted_calm_busy, thirty.persisted_calm) == (0, 2)
    assert sixty.forecast_accuracy == 1
    assert sixty.forecast_calm_miss_rate is None
    assert "30분" in format_table([thirty, sixty])


def test_empty_lead_has_no_rates():
    (report,) = summarize([], [120])

    assert report.targets == 0
    assert report.forecast_accuracy is None
    assert report.as_dict()["forecast_accuracy"] is None


def _at(hour, minute=0):
    return datetime(2026, 12, 1, hour, minute, tzinfo=KST)


@requires_db
def test_comparison_uses_only_values_visible_before_the_lead(seeded_place, clean_database):
    target = _at(15)
    snapshots = [
        # (관측, 수집, 단계)
        (_at(13, 55), _at(13, 58), 2),
        (_at(14, 25), _at(14, 28), 1),
        (_at(14, 55), _at(14, 58), 2),
        (_at(15, 3), _at(15, 6), 3),  # 대상 시각에 가장 가까운 관측
    ]
    history = [
        # (원본 관측, 수집, 단계)
        (_at(11, 45), _at(11, 50), 4),  # 120분 전 기준으로 60분 넘게 지난 수집이라 숨겨진다
        (_at(13, 55), _at(13, 59), 1),
        (_at(14, 25), _at(14, 29), 2),
        (_at(14, 40), _at(14, 45), 4),  # 30분 전 이후 수집이라 쓰지 않는다
    ]
    with clean_database.connection() as connection:
        for observed_at, collected_at, level in snapshots:
            connection.execute(
                """INSERT INTO crowd_now.place_snapshots
                     (place_id, observed_at, collected_at, kind, crowd_level)
                   VALUES (%s, %s, %s, 'light', %s)""",
                (seeded_place, observed_at, collected_at, level),
            )
        for source_observed_at, collected_at, level in history:
            connection.execute(
                """INSERT INTO crowd_now.place_forecast_history
                     (place_id, source_observed_at, collected_at, forecast_at, crowd_level)
                   VALUES (%s, %s, %s, %s, %s)""",
                (seeded_place, source_observed_at, collected_at, target, level),
            )
        connection.commit()

    rows = ForecastHistoryRepository(clean_database).comparison_rows(
        target - timedelta(hours=1), target + timedelta(hours=1), [30, 60, 120]
    )

    assert [
        (row["lead_minutes"], row["actual_level"], row["forecast_level"], row["persisted_level"])
        for row in rows
    ] == [
        (30, 3, 2, 1),
        (60, 3, 1, 2),
        (120, 3, None, None),
    ]
