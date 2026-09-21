"""라우터 공용 의존성. 앱 상태의 DB·설정을 꺼내고 조건부 요청을 처리한다."""

import hmac
from datetime import UTC, datetime

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from backend.api.errors import ApiError
from backend.config import Settings
from backend.db import Database
from backend.services.listing import etag


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


def database_of(request: Request) -> Database:
    value = getattr(request.app.state, "database", None)
    if value is None:
        # lifespan이 돌지 않는 환경(테스트 전송)이나 기동 시 연결 실패 뒤 복구를 위해 한 번 더 시도한다.
        from backend.main import open_database

        value = open_database(request.app)
    if value is None:
        raise ApiError("unavailable", "데이터베이스에 연결되어 있지 않습니다.")
    return value


def metro_of(request: Request):
    return request.app.state.metro


def now() -> datetime:
    return datetime.now(UTC)


def require_admin(request: Request) -> None:
    secret = settings_of(request).admin_secret.get_secret_value().strip()
    if not secret:
        raise ApiError("not_found", "관리 API가 비활성화되어 있습니다.")
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token.strip(), secret):
        raise ApiError("unauthorized", "인증이 필요합니다.")


def cached(request: Request, payload, max_age: int = 30) -> Response:
    """ETag가 같으면 304, 다르면 본문과 함께 캐시 헤더를 붙여 돌려준다."""
    data = payload.model_dump(mode="json")
    tag = etag(data)
    headers = {"ETag": tag, "Cache-Control": f"public, max-age={max_age}"}
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return JSONResponse(content=data, headers=headers)


def no_store(payload) -> Response:
    return JSONResponse(
        content=payload.model_dump(mode="json"),
        headers={"Cache-Control": "no-store"},
    )
