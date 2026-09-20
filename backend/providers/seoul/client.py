from urllib.parse import quote

import httpx


class SeoulApiError(RuntimeError):
    pass


class SeoulApiClient:
    def __init__(
        self,
        api_key: str,
        http: httpx.AsyncClient | None = None,
        base_url: str = "http://openapi.seoul.go.kr:8088",
    ):
        self.api_key = api_key
        self.http = http or httpx.AsyncClient(timeout=30)
        self._owns_http = http is None
        self.base_url = base_url.rstrip("/")

    async def close(self) -> None:
        if self._owns_http:
            await self.http.aclose()

    async def fetch(self, external_code: str, *, full: bool) -> dict:
        service = "citydata" if full else "citydata_ppltn"
        key = quote(self.api_key, safe="")
        place = quote(external_code, safe="")
        url = f"{self.base_url}/{key}/json/{service}/1/5/{place}"
        try:
            response = await self.http.get(url)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise SeoulApiError(f"서울시 API 요청 실패: {error}") from error
        result = self._find_result(payload)
        code = str(result.get("CODE") or "") if result else ""
        if code and code != "INFO-000":
            message = result.get("MESSAGE") or "알 수 없는 오류"
            raise SeoulApiError(f"서울시 API 오류 {code}: {message}")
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
