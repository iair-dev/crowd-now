from urllib.parse import quote
from xml.etree import ElementTree

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential


class SeoulApiError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        http_status: int | None = None,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.retryable = retryable


class SeoulRetryableError(RuntimeError):
    def __init__(self, status_code: int):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


class SeoulApiClient:
    def __init__(
        self,
        api_key: str,
        http: httpx.AsyncClient | None = None,
        base_url: str = "http://openapi.seoul.go.kr:8088",
        retry_wait=None,
    ):
        self.api_key = api_key
        self.http = http or httpx.AsyncClient(timeout=30)
        self._owns_http = http is None
        self.base_url = base_url.rstrip("/")
        self.retry_wait = retry_wait or wait_exponential(multiplier=2, min=2, max=8)
        self.last_request_attempts = 0

    async def close(self) -> None:
        if self._owns_http:
            await self.http.aclose()

    async def fetch(self, external_code: str, *, full: bool) -> dict:
        self.last_request_attempts = 0
        service = "citydata" if full else "citydata_ppltn"
        key = quote(self.api_key, safe="")
        place = quote(external_code, safe="")
        return await self._get(f"{self.base_url}/{key}/json/{service}/1/5/{place}")

    async def fetch_culture_events(self, start: int, end: int) -> dict:
        """서울시 문화행사 정보 한 페이지. 범위를 넘으면 빈 응답을 돌려준다."""
        self.last_request_attempts = 0
        key = quote(self.api_key, safe="")
        try:
            return await self._get(f"{self.base_url}/{key}/json/culturalEventInfo/{start}/{end}/")
        except SeoulApiError as error:
            if error.code == "INFO-200":  # 해당하는 데이터가 없습니다
                return {}
            raise

    async def _get(self, url: str) -> dict:
        try:
            payload = await self._request(url)
        except SeoulRetryableError as error:
            raise SeoulApiError(
                f"서울시 API 요청 실패: {error}",
                http_status=error.status_code,
                retryable=True,
            ) from None
        except httpx.HTTPStatusError as error:
            raise SeoulApiError(
                f"서울시 API 요청 실패: {self._safe_error(error)}",
                http_status=error.response.status_code,
            ) from None
        except httpx.TransportError as error:
            raise SeoulApiError(f"서울시 API 요청 실패: {self._safe_error(error)}", retryable=True) from None
        except ValueError as error:
            raise SeoulApiError(f"서울시 API 요청 실패: {self._safe_error(error)}") from None
        result = self._find_result(payload)
        code = str(result.get("CODE") or result.get("RESULT.CODE") or "") if result else ""
        if code and code != "INFO-000":
            message = result.get("MESSAGE") or result.get("RESULT.MESSAGE") or "알 수 없는 오류"
            raise SeoulApiError(f"서울시 API 오류 {code}: {self._redact(message)}", code=code)
        return payload

    def _safe_error(self, error: Exception) -> str:
        return self._redact(error)

    def _redact(self, value: object) -> str:
        message = str(value)
        for secret in {self.api_key, quote(self.api_key, safe="")}:
            if secret:
                message = message.replace(secret, "***")
        return message

    async def _request(self, url: str) -> dict:
        retrying = AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=self.retry_wait,
            retry=retry_if_exception_type((httpx.TransportError, SeoulRetryableError)),
            reraise=True,
        )
        async for attempt in retrying:
            with attempt:
                self.last_request_attempts += 1
                response = await self.http.get(url)
                if response.status_code == 429 or response.status_code >= 500:
                    raise SeoulRetryableError(response.status_code)
                response.raise_for_status()
                return self._decode_response(response)
        raise AssertionError("재시도 루프가 결과 없이 종료되었습니다")

    @staticmethod
    def _decode_response(response: httpx.Response) -> dict:
        try:
            payload = response.json()
        except ValueError as json_error:
            try:
                root = ElementTree.fromstring(response.text)
            except ElementTree.ParseError:
                raise json_error from None
            code = root.findtext(".//CODE")
            message = root.findtext(".//MESSAGE")
            if not code:
                raise json_error
            return {"RESULT": {"CODE": code, "MESSAGE": message}}
        if not isinstance(payload, dict):
            raise ValueError("서울시 API 응답이 JSON 객체가 아닙니다")
        return payload

    @classmethod
    def _find_result(cls, value: object) -> dict | None:
        if isinstance(value, dict):
            if isinstance(value.get("RESULT"), dict):
                return value["RESULT"]
            for child in value.values():
                found = cls._find_result(child)
                if found:
                    return found
        elif isinstance(value, list):
            for child in value:
                found = cls._find_result(child)
                if found:
                    return found
        return None
