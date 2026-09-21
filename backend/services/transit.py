"""도착 정보를 조회 시점에 갱신한다.

혼잡도나 날씨와 달리 열차 도착은 분 단위로 무의미해진다. 수집해 저장한 값은
티어에 따라 10~60분 묵으므로, 상세 화면을 열 때 실시간 지하철 API로 다시 받는다.
키가 없거나 하루 예산을 넘겼거나 출처가 응답하지 않으면 저장된 값을 그대로 쓴다.
"""

from backend.api.schemas import LiveTransit, SubwayArrival, SubwayStation
from backend.providers.seoul.metro import LiveArrival, MetroClient


def _to_schema(arrival: LiveArrival) -> SubwayArrival:
    return SubwayArrival(
        route=arrival.route,
        direction=arrival.direction,
        message=arrival.message,
        status=arrival.status,
        seconds=arrival.seconds,
    )


async def live_transit(stored: dict | None, client: MetroClient) -> LiveTransit:
    stations = [
        SubwayStation(**station) for station in (stored or {}).get("subway") or [] if station
    ]
    if not stations or not client.enabled:
        return LiveTransit(subway=stations, live=False)

    live = await client.arrivals([station.station for station in stations if station.station])
    if not live:
        return LiveTransit(subway=stations, live=False)

    received: list = []
    merged: list[SubwayStation] = []
    for station in stations:
        arrivals = live.get(station.station or "")
        if arrivals is None:
            merged.append(station)
            continue
        # 한 역에 여러 노선이 서면 응답에 모두 섞여 온다. 저장된 값이 알려 준 노선만 남긴다.
        # 노선을 모르면(매핑에 없는 코드) 거르지 않는다. 빈 목록을 보여주는 것보다 낫다.
        same_line = [item for item in arrivals if station.line and item.line == station.line]
        picked = same_line or arrivals
        received += [item.received_at for item in picked if item.received_at]
        merged.append(station.model_copy(update={"arrivals": [_to_schema(item) for item in picked]}))

    return LiveTransit(
        subway=merged,
        live=True,
        received_at=max(received) if received else None,
    )
