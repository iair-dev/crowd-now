import httpx
import pytest
import respx
from tenacity import wait_none

from backend.providers.seoul.client import SeoulApiClient, SeoulApiError


@respx.mock
async def test_client_uses_light_endpoint():
    route = respx.get(url__regex=r".*/json/citydata_ppltn/1/5/POI009$").mock(
        return_value=httpx.Response(
            200,
            json={"RESULT": {"RESULT.CODE": "INFO-000", "RESULT.MESSAGE": "정상"}},
        )
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient("key", http=http, base_url="https://example.test")
        payload = await client.fetch("POI009", full=False)

    assert route.called
    assert "RESULT" in payload


@respx.mock
async def test_api_result_error_is_raised():
    respx.get(url__regex=r".*").mock(
        return_value=httpx.Response(200, json={"RESULT": {"CODE": "ERROR-301", "MESSAGE": "키 오류"}})
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient("bad", http=http, base_url="https://example.test")
        with pytest.raises(SeoulApiError, match="ERROR-301") as error:
            await client.fetch("POI009", full=True)

    assert error.value.code == "ERROR-301"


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
        await client.fetch("POI009", full=True)

    assert route.call_count == 2


@respx.mock
async def test_xml_error_preserves_provider_code():
    respx.get(url__regex=r".*").mock(
        return_value=httpx.Response(
            200,
            text="<RESULT><CODE>INFO-100</CODE><MESSAGE>인증키가 유효하지 않습니다.</MESSAGE></RESULT>",
            headers={"content-type": "application/xml"},
        )
    )
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient("bad", http=http, base_url="https://example.test")
        with pytest.raises(SeoulApiError, match="INFO-100") as error:
            await client.fetch("POI009", full=True)

    assert error.value.code == "INFO-100"


@respx.mock
async def test_rate_limit_status_survives_retries():
    route = respx.get(url__regex=r".*").mock(return_value=httpx.Response(429))
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient(
            "key",
            http=http,
            base_url="https://example.test",
            retry_wait=wait_none(),
        )
        with pytest.raises(SeoulApiError) as error:
            await client.fetch("POI009", full=True)

    assert route.call_count == 3
    assert client.last_request_attempts == 3
    assert error.value.http_status == 429
    assert error.value.retryable is True


@respx.mock
async def test_transport_timeout_is_retried_and_classified():
    route = respx.get(url__regex=r".*").mock(side_effect=httpx.ReadTimeout("timeout"))
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient(
            "key",
            http=http,
            base_url="https://example.test",
            retry_wait=wait_none(),
        )
        with pytest.raises(SeoulApiError) as error:
            await client.fetch("POI009", full=True)

    assert route.call_count == 3
    assert client.last_request_attempts == 3
    assert error.value.http_status is None
    assert error.value.retryable is True


@respx.mock
async def test_http_error_does_not_expose_api_key():
    api_key = "real-secret/key"
    respx.get(url__regex=r".*").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as http:
        client = SeoulApiClient(api_key, http=http, base_url="https://example.test")
        with pytest.raises(SeoulApiError) as error:
            await client.fetch("POI009", full=True)

    message = str(error.value)
    assert api_key not in message
    assert "real-secret%2Fkey" not in message
    assert "***" in message
    assert error.value.__suppress_context__ is True
