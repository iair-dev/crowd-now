"""실시간 지하철 오픈API.

`citydata`의 `SUB_STTS`에도 도착 정보가 들어오지만, 그 값은 수집 시점의 것이라
티어에 따라 10~60분 묵는다. "3분 후"는 1분만 지나도 거짓말이 되므로 도착 정보만은
화면을 열 때 직접 받아 온다.

이 API는 다른 열린데이터광장 API와 달리 **인증키 1개당 하루 1,000회** 제한이 있다.
그래서 저장하지 않고 요청 시점에만 부르며, 같은 역은 짧게 캐시하고, 하루 예산을
넘기면 조용히 포기해 호출자가 저장된 값으로 되돌아가게 한다.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

logger = logging.getLogger("backend.metro")

# subwayId는 노선 코드다. 응답에 노선 이름이 없어 직접 옮긴다.
LINE_NAMES = {
    "1001": "1", "1002": "2", "1003": "3", "1004": "4", "1005": "5",
    "1006": "6", "1007": "7", "1008": "8", "1009": "9",
    "1061": "중앙", "1063": "경의중앙", "1065": "공항철도", "1067": "경춘",
    "1071": "수인분당", "1075": "분당", "1077": "신분당", "1092": "우이신설",
    "1093": "서해", "1081": "경강", "1032": "GTX-A",
}


@dataclass(frozen=True, slots=True)
class LiveArrival:
    route: str | None
    direction: str | None
    message: str | None
    status: str | None
    seconds: int | None
    line: str | None
    received_at: datetime | None


def _int_or_none(value: object) -> int | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _received_at(value: object, timezone: ZoneInfo) -> datetime | None:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone)
    except (TypeError, ValueError):
        return None


class MetroClient:
    def __init__(
        self,
        api_key: str,
        *,
        http: httpx.AsyncClient | None = None,
        base_url: str = "http://swopenapi.seoul.go.kr/api/subway",
        ttl_seconds: float = 20,
        daily_budget: int = 900,
        timezone: str = "Asia/Seoul",
        clock=time.monotonic,
        today=None,
    ):
        self.api_key = api_key.strip()
        self.http = http or httpx.AsyncClient(timeout=6)
        self._owns_http = http is None
        self.base_url = base_url.rstrip("/")
        self.ttl_seconds = ttl_seconds
        self.daily_budget = daily_budget
        self.timezone = ZoneInfo(timezone)
        self.clock = clock
        self.today = today or (lambda: datetime.now(self.timezone).date())
        self._cache: dict[str, tuple[float, list[LiveArrival]]] = {}
        self._budget_date: date | None = None
        self._used_today = 0

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    @property
    def used_today(self) -> int:
        self._roll_budget()
        return self._used_today

    async def close(self) -> None:
        if self._owns_http:
            await self.http.aclose()

    async def arrivals(self, stations: list[str]) -> dict[str, list[LiveArrival]]:
        """역 이름별 실시간 도착. 받지 못한 역은 결과에서 빠진다."""
        if not self.enabled:
            return {}
        wanted = list(dict.fromkeys(name for name in stations if name))
        results = await asyncio.gather(
            *(self._station(name) for name in wanted), return_exceptions=True
        )
        out: dict[str, list[LiveArrival]] = {}
        for name, result in zip(wanted, results, strict=True):
            if isinstance(result, list):
                out[name] = result
        return out

    async def _station(self, station: str) -> list[LiveArrival] | None:
        cached = self._cache.get(station)
        if cached and self.clock() - cached[0] < self.ttl_seconds:
            return cached[1]
        if not self._take_budget():
            return None
        key = quote(self.api_key, safe="")
        url = f"{self.base_url}/{key}/json/realtimeStationArrival/0/20/{quote(station, safe='')}"
        try:
            response = await self.http.get(url)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            # 도착 정보는 없어도 화면이 동작한다. 저장된 값으로 되돌아가게 조용히 포기한다.
            logger.warning(
                "실시간 지하철 조회 실패",
                extra={"station": station, "error": self._redact(error)},
            )
            return None
        code = str((payload.get("errorMessage") or {}).get("code", ""))
        if code and code != "INFO-000":
            message = str((payload.get("errorMessage") or {}).get("message", ""))
            logger.warning(
                "실시간 지하철 오류 응답",
                extra={"station": station, "code": code, "detail": message},
            )
            return None
        arrivals = [self._arrival(row) for row in payload.get("realtimeArrivalList") or []]
        self._cache[station] = (self.clock(), arrivals)
        return arrivals

    def _arrival(self, row: dict) -> LiveArrival:
        return LiveArrival(
            route=(row.get("trainLineNm") or "").strip() or None,
            direction=(row.get("updnLine") or "").strip() or None,
            message=(row.get("arvlMsg2") or "").strip() or None,
            status=(row.get("btrainSttus") or "").strip() or None,
            seconds=_int_or_none(row.get("barvlDt")),
            line=LINE_NAMES.get(str(row.get("subwayId") or "").strip()),
            received_at=_received_at(row.get("recptnDt"), self.timezone),
        )

    def _roll_budget(self) -> None:
        current = self.today()
        if self._budget_date != current:
            self._budget_date = current
            self._used_today = 0

    def _take_budget(self) -> bool:
        if self.daily_budget <= 0:
            return True
        self._roll_budget()
        if self._used_today >= self.daily_budget:
            return False
        self._used_today += 1
        return True

    def _redact(self, value: object) -> str:
        message = str(value)
        for secret in {self.api_key, quote(self.api_key, safe="")}:
            if secret:
                message = message.replace(secret, "***")
        return message
