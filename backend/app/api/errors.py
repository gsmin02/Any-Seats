"""오류 응답에 공통 형식과 server_now를 붙인다."""

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.deps import get_now
from app.errors import ApiError

# 라우팅 단계에서 나는 오류(없는 경로, 허용되지 않은 메서드)의 코드와 안내 문구
_HTTP_ERRORS = {
    404: ("NOT_FOUND", "요청한 주소를 찾을 수 없습니다."),
    405: ("METHOD_NOT_ALLOWED", "허용되지 않은 요청 방식입니다."),
}


def _error_response(
    request: Request, status_code: int, content: dict, headers: dict | None = None
) -> JSONResponse:
    content = {**content, "server_now": get_now(request)}
    return JSONResponse(status_code=status_code, content=jsonable_encoder(content), headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        content = {"code": exc.code, "message": exc.message, **exc.extra}
        return _error_response(request, exc.status_code, content)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        content = {
            "code": "INVALID_REQUEST",
            "message": "요청 형식이 올바르지 않습니다.",
            "detail": exc.errors(),
        }
        return _error_response(request, 422, content)

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        code, message = _HTTP_ERRORS.get(
            exc.status_code, (f"HTTP_{exc.status_code}", str(exc.detail))
        )
        content = {"code": code, "message": message}
        return _error_response(request, exc.status_code, content, exc.headers)
