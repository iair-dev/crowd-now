"""API 오류 형식. 본문은 항상 {"error": {"code", "message"}}."""

from fastapi import Request
from fastapi.responses import JSONResponse

STATUS_CODES = {
    "invalid_parameter": 400,
    "unauthorized": 401,
    "not_found": 404,
    "rate_limited": 429,
    "unavailable": 503,
}


class ApiError(Exception):
    def __init__(self, code: str, message: str, status_code: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code or STATUS_CODES.get(code, 400)


def body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


async def handle_api_error(_: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content=body(error.code, error.message))


async def handle_unexpected(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content=body("internal_error", "요청을 처리하지 못했습니다."),
    )
