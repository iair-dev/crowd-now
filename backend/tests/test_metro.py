"""실시간 지하철 조회. 실패해도 저장된 값으로 되돌아가는지를 주로 본다."""

from datetime import date

import httpx
import pytest

from backend.api.schemas import LiveTransit
from backend.providers.seoul.metro import MetroClient
from backend.services.transit import live_transit

STORED = {
    "subway": [
        {
            "station": "동대문",
            "line": "4",
            "lat": 37.57,
            "lng": 127.0,
            "arrivals": [{"route": "저장된 열차", "message": "10분 후", "seconds": 600}],
        }
    ]
}


def payload(rows):
    return {"errorMessage": {"code": "INFO-000"}, "realtimeArrivalList": rows}


def row(*, line="1004", message="3분 후", train="불암산행 - 혜화방면"):
    return {
        "subwayId": line,
        "statnNm": "동대문",
        "trainLineNm": train,
        "arvlMsg2": message,
        "barvlDt": "180",
        "updnLine": "상행",
        "btrainSttus": "일반",
        "recptnDt": "2026-09-21 22:52:55",
    }


def client_with(handler, **kwargs):
    transport = httpx.MockTransport(handler)
    return MetroClient("key", http=httpx.AsyncClient(transport=transport), **kwargs)


@pytest.mark.asyncio
async def test_키가_없으면_저장된_값을_그대로_쓴다():
    result = await live_transit(STORED, MetroClient(""))
    assert result.live is False
    assert result.subway[0].arrivals[0].message == "10분 후"


@pytest.mark.asyncio
async def test_실시간_값으로_도착을_교체한다():
    client = client_with(lambda request: httpx.Response(200, json=payload([row()])))
    result = await live_transit(STORED, client)
    assert result.live is True
    assert [arrival.message for arrival in result.subway[0].arrivals] == ["3분 후"]
    assert result.received_at is not None
    # 역 정보 자체는 저장된 값을 유지해야 지도에 찍을 좌표가 남는다.
    assert result.subway[0].lat == 37.57
    await client.close()


@pytest.mark.asyncio
async def test_같은_역의_다른_노선은_거른다():
    rows = [row(line="1004", message="3분 후"), row(line="1001", message="8분 후")]
    client = client_with(lambda request: httpx.Response(200, json=payload(rows)))
    result = await live_transit(STORED, client)
    assert [arrival.message for arrival in result.subway[0].arrivals] == ["3분 후"]
    await client.close()


@pytest.mark.asyncio
async def test_노선이_하나도_안_맞으면_거르지_않는다():
    # 매핑에 없는 노선 코드가 오더라도 빈 목록을 보여주는 것보다는 낫다.
    rows = [row(line="9999", message="5분 후")]
    client = client_with(lambda request: httpx.Response(200, json=payload(rows)))
    result = await live_transit(STORED, client)
    assert [arrival.message for arrival in result.subway[0].arrivals] == ["5분 후"]
    await client.close()


@pytest.mark.asyncio
async def test_출처가_실패하면_저장된_값으로_되돌아간다():
    client = client_with(lambda request: httpx.Response(500))
    result = await live_transit(STORED, client)
    assert result.live is False
    assert result.subway[0].arrivals[0].message == "10분 후"
    await client.close()


@pytest.mark.asyncio
async def test_오류_코드_응답도_실패로_본다():
    body = {"errorMessage": {"code": "ERROR-337", "message": "일별 트래픽 제한"}}
    client = client_with(lambda request: httpx.Response(200, json=body))
    result = await live_transit(STORED, client)
    assert result.live is False
    await client.close()


@pytest.mark.asyncio
async def test_같은_역은_TTL_안에서_다시_부르지_않는다():
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, json=payload([row()]))

    now = [100.0]
    client = client_with(handler, ttl_seconds=20, clock=lambda: now[0])
    await client.arrivals(["동대문"])
    await client.arrivals(["동대문"])
    assert len(calls) == 1
    now[0] += 30
    await client.arrivals(["동대문"])
    assert len(calls) == 2
    await client.close()


@pytest.mark.asyncio
async def test_하루_예산을_넘기면_부르지_않는다():
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, json=payload([row()]))

    now = [100.0]
    client = client_with(handler, ttl_seconds=0, daily_budget=2, clock=lambda: now[0])
    for _ in range(4):
        now[0] += 1
        await client.arrivals(["동대문"])
    assert len(calls) == 2
    assert client.used_today == 2
    # 저장된 값으로 되돌아간다.
    assert (await live_transit(STORED, client)).live is False
    await client.close()


@pytest.mark.asyncio
async def test_날짜가_바뀌면_예산이_초기화된다():
    days = [date(2026, 9, 21)]
    client = client_with(
        lambda request: httpx.Response(200, json=payload([row()])),
        ttl_seconds=0,
        daily_budget=1,
        today=lambda: days[0],
    )
    await client.arrivals(["동대문"])
    assert client.used_today == 1
    days[0] = date(2026, 9, 22)
    assert client.used_today == 0
    await client.close()


@pytest.mark.asyncio
async def test_지하철_정보가_없는_장소는_그대로_비어_있다():
    result = await live_transit(None, MetroClient("key"))
    assert result == LiveTransit(subway=[], live=False)
