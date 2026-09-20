from datetime import datetime, timedelta

import pytest

from backend.domain.time import KST
from backend.scheduling.planner import PlaceSchedule, Planner, QuotaState, next_due_at

NOW = datetime(2026, 9, 20, 12, 0, tzinfo=KST)


def place(
    place_id: int,
    *,
    tier: int = 1,
    name: str | None = None,
    light_due: bool = True,
    full_due: bool = False,
    enabled: bool = True,
) -> PlaceSchedule:
    return PlaceSchedule(
        id=place_id,
        external_code=f"POI{place_id:03d}",
        name=name or f"장소 {place_id:03d}",
        tier=tier,
        next_light_at=NOW - timedelta(minutes=1) if light_due else NOW + timedelta(minutes=1),
        next_full_at=NOW - timedelta(minutes=1) if full_due else NOW + timedelta(minutes=1),
        enabled=enabled,
    )


def planner(active_place_limit: int = 0) -> Planner:
    return Planner(
        light_interval={1: timedelta(minutes=5), 2: timedelta(minutes=10), 3: timedelta(minutes=15)},
        full_interval={1: timedelta(minutes=10), 2: timedelta(minutes=30), 3: timedelta(minutes=60)},
        active_place_limit=active_place_limit,
    )


def test_selects_only_due_enabled_places():
    plan = planner().plan(
        [place(1), place(2, light_due=False), place(3, enabled=False)],
        QuotaState(limit=0, used_today=0),
        NOW,
    )

    assert [(task.place.id, task.kind) for task in plan.tasks] == [(1, "light")]


def test_full_collection_subsumes_light_when_both_are_due():
    plan = planner().plan(
        [place(1, light_due=True, full_due=True)],
        QuotaState(limit=0, used_today=0),
        NOW,
    )

    assert len(plan.tasks) == 1
    assert plan.tasks[0].kind == "full"
    assert plan.tasks[0].covers_light is True


def test_disabled_full_interval_falls_back_to_light():
    value = Planner(
        light_interval={1: timedelta(minutes=30)},
        full_interval={1: timedelta(0)},
    ).plan(
        [place(1, full_due=True)],
        QuotaState(limit=1000, used_today=0),
        NOW,
    )

    assert [task.kind for task in value.tasks] == ["light"]


def test_active_limit_is_applied_by_tier_then_name():
    plan = planner(active_place_limit=2).plan(
        [place(1, tier=2), place(2, tier=1, name="나"), place(3, tier=1, name="가")],
        QuotaState(limit=0, used_today=0),
        NOW,
    )

    assert [task.place.id for task in plan.tasks] == [3, 2]


def test_remaining_budget_is_spread_over_remaining_hours():
    places = [place(index, tier=1 if index <= 5 else 2) for index in range(1, 21)]
    plan = planner().plan(
        places,
        QuotaState(limit=1000, used_today=500, used_last_hour=35),
        NOW,
    )

    assert plan.hourly_allowance == pytest.approx(500 / 12)
    assert plan.available_slots == 6
    assert len(plan.tasks) == 6
    assert [task.place.tier for task in plan.tasks] == [1, 1, 1, 1, 1, 2]


def test_default_phase_a_keeps_twenty_places_within_hourly_budget():
    plan = Planner(
        light_interval={1: timedelta(minutes=30), 2: timedelta(minutes=30), 3: timedelta(minutes=30)},
        full_interval={1: timedelta(0), 2: timedelta(0), 3: timedelta(0)},
        active_place_limit=20,
    ).plan(
        [place(index, tier=1 if index <= 10 else 2) for index in range(1, 31)],
        QuotaState(limit=1000, used_today=500, used_last_hour=20),
        NOW,
    )

    assert plan.hourly_allowance == pytest.approx(500 / 12)
    assert len(plan.tasks) == 20


def test_exhausted_quota_returns_no_tasks():
    plan = planner().plan(
        [place(1)],
        QuotaState(limit=1000, used_today=1000),
        NOW,
    )

    assert plan.tasks == ()
    assert plan.quota_remaining == 0


def test_unlimited_quota_selects_every_due_task():
    plan = planner().plan(
        [place(index) for index in range(1, 51)],
        QuotaState(limit=0, used_today=20000, used_last_hour=1000),
        NOW,
    )

    assert len(plan.tasks) == 50
    assert plan.hourly_allowance is None
    assert plan.available_slots is None


def test_next_due_is_based_on_completion_time():
    task = (
        planner()
        .plan(
            [place(1)],
            QuotaState(limit=0, used_today=0),
            NOW,
        )
        .tasks[0]
    )

    assert next_due_at(task, NOW + timedelta(seconds=20)) == NOW + timedelta(minutes=5, seconds=20)


def test_naive_time_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        planner().plan([place(1)], QuotaState(limit=0, used_today=0), NOW.replace(tzinfo=None))
