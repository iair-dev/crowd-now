import httpx
import pytest
import respx
from tenacity import wait_none

from backend.providers.seoul.client import SeoulApiClient, SeoulApiError


@respx.mock
async def test_client_uses_light_endpoint():
    route = respx.get(url__regex=r".*/json/citydata_ppltn/1/5/POI008$").mock(
        return_value=httpx.Response(200, json={"CITYDATA": {"RESULT": {"CODE": "INFO-000"}}})
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient("key", http=http, base_url="https://example.test")
        payload = await client.fetch("POI008", full=False)

    assert route.called
    assert "CITYDATA" in payload


@respx.mock
async def test_api_result_error_is_raised():
    respx.get(url__regex=r".*").mock(
        return_value=httpx.Response(200, json={"RESULT": {"CODE": "ERROR-301", "MESSAGE": "키 오류"}})
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient("bad", http=http, base_url="https://example.test")
        with pytest.raises(SeoulApiError, match="ERROR-301"):
            await client.fetch("POI008", full=True)


@respx.mock
async def test_server_error_is_retried():
    route = respx.get(url__regex=r".*").mock(
        side_effect=[
            httpx.Response(500),
            httpx.Response(200, json={"CITYDATA": {"RESULT": {"CODE": "INFO-000"}}}),
        ]
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient(
            "key",
            http=http,
            base_url="https://example.test",
            retry_wait=wait_none(),
        )
        await client.fetch("POI008", full=True)

    assert route.call_count == 2
