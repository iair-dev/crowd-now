"""서울시 문화행사 정보 주기 동기화.

데이터셋은 시작일 내림차순으로 2만 건 가까이 된다. 오래 이어지는 상설 전시도 있어
날짜로 끊지 않고 전체를 받은 뒤, 오늘 이후에 끝나는 행사만 남긴다.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Protocol

from backend.domain.time import KST
from backend.providers.seoul.culture import CultureEvent, map_event
from backend.repositories.culture import CultureRepository

RETRY_AFTER = timedelta(minutes=30)


class CultureClient(Protocol):
    async def fetch_culture_events(self, start: int, end: int) -> dict: ...


class CultureSync:
    def __init__(
        self,
        client: CultureClient,
        repository: CultureRepository,
        *,
        interval: timedelta,
        page_size: int = 1000,
        max_pages: int = 40,
    ):
        self.client = client
        self.repository = repository
        self.interval = interval
        self.page_size = page_size
        self.max_pages = max_pages
        self.next_at: datetime | None = None

    async def run_due(self, now: datetime) -> int | None:
        if self.interval <= timedelta(0) or (self.next_at is not None and now < self.next_at):
            return None
        # 실패해도 매 tick 다시 부르지 않도록 먼저 재시도 시각을 잡는다.
        self.next_at = now + RETRY_AFTER
        events = await self.fetch_current(now)
        count = await asyncio.to_thread(self.repository.replace, events, now)
        self.next_at = now + self.interval
        return count

    async def fetch_current(self, now: datetime) -> list[CultureEvent]:
        today = now.astimezone(KST).date()
        events: list[CultureEvent] = []
        for page in range(self.max_pages):
            start = page * self.page_size + 1
            payload = await self.client.fetch_culture_events(start, start + self.page_size - 1)
            rows = (payload.get("culturalEventInfo") or {}).get("row") or []
            for row in rows:
                event = map_event(row)
                if event and (event.ends_on is None or event.ends_on >= today):
                    events.append(event)
            if len(rows) < self.page_size:
                return events
        raise RuntimeError(f"문화행사 정보가 {self.max_pages * self.page_size}건을 넘습니다")
