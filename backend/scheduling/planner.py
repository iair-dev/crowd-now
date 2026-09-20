import math
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

CollectionKind = Literal["light", "full"]


@dataclass(frozen=True, slots=True)
class PlaceSchedule:
    id: int
    external_code: str
    name: str
    tier: int
    next_light_at: datetime
    next_full_at: datetime
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class QuotaState:
    limit: int
    used_today: int
    used_last_hour: int = 0

    @property
    def unlimited(self) -> bool:
        return self.limit == 0

    @property
    def remaining(self) -> int | None:
        return None if self.unlimited else max(0, self.limit - self.used_today)


@dataclass(frozen=True, slots=True)
class CollectionTask:
    place: PlaceSchedule
    kind: CollectionKind
    due_at: datetime
    interval: timedelta
    covers_light: bool = False


@dataclass(frozen=True, slots=True)
class Plan:
    tasks: tuple[CollectionTask, ...]
    hourly_allowance: float | None
    available_slots: int | None
    quota_remaining: int | None


class Planner:
    def __init__(
        self,
        *,
        light_interval: dict[int, timedelta],
        full_interval: dict[int, timedelta],
        active_place_limit: int = 0,
        timezone: str = "Asia/Seoul",
    ):
        self.light_interval = light_interval
        self.full_interval = full_interval
        self.active_place_limit = active_place_limit
        self.timezone = ZoneInfo(timezone)

    def plan(self, places: list[PlaceSchedule], quota: QuotaState, now: datetime) -> Plan:
        if now.tzinfo is None:
            raise ValueError("Planner의 now는 timezone-aware datetime이어야 합니다")
        candidates = self._due_tasks(self._active_places(places), now)
        allowance, slots = self._budget(quota, now)
        selected = candidates if slots is None else candidates[:slots]
        return Plan(
            tasks=tuple(selected),
            hourly_allowance=allowance,
            available_slots=slots,
            quota_remaining=quota.remaining,
        )

    def _active_places(self, places: list[PlaceSchedule]) -> list[PlaceSchedule]:
        enabled = sorted(
            (place for place in places if place.enabled),
            key=lambda place: (place.tier, place.name, place.id),
        )
        return enabled[: self.active_place_limit] if self.active_place_limit else enabled

    def _due_tasks(self, places: list[PlaceSchedule], now: datetime) -> list[CollectionTask]:
        tasks = []
        for place in places:
            light_interval = self._interval(self.light_interval, place.tier)
            full_interval = self._interval(self.full_interval, place.tier)
            full_due = full_interval > timedelta(0) and place.next_full_at <= now
            light_due = light_interval > timedelta(0) and place.next_light_at <= now
            if full_due:
                tasks.append(
                    CollectionTask(
                        place=place,
                        kind="full",
                        due_at=place.next_full_at,
                        interval=full_interval,
                        covers_light=light_due,
                    )
                )
            elif light_due:
                tasks.append(
                    CollectionTask(
                        place=place,
                        kind="light",
                        due_at=place.next_light_at,
                        interval=light_interval,
                    )
                )
        return sorted(tasks, key=lambda task: (task.place.tier, task.due_at, task.place.name, task.place.id))

    @staticmethod
    def _interval(intervals: dict[int, timedelta], tier: int) -> timedelta:
        try:
            return intervals[tier]
        except KeyError:
            raise ValueError(f"티어 {tier}의 수집 주기가 없습니다") from None

    def _budget(self, quota: QuotaState, now: datetime) -> tuple[float | None, int | None]:
        if quota.unlimited:
            return None, None
        remaining = quota.remaining or 0
        if remaining == 0:
            return 0.0, 0
        local_now = now.astimezone(self.timezone)
        tomorrow = local_now.date() + timedelta(days=1)
        midnight = datetime.combine(tomorrow, time.min, tzinfo=self.timezone)
        remaining_hours = max((midnight - local_now).total_seconds() / 3600, 1 / 3600)
        hourly_allowance = remaining / remaining_hours
        slots = max(0, math.floor(hourly_allowance) - quota.used_last_hour)
        return hourly_allowance, min(remaining, slots)


def next_due_at(task: CollectionTask, completed_at: datetime) -> datetime:
    if completed_at.tzinfo is None:
        raise ValueError("completed_at은 timezone-aware datetime이어야 합니다")
    return completed_at + task.interval
