"""오류 응답에 공통 형식과 server_now를 붙인다."""

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.deps import get_now
from app.errors import ApiError


def _error_response(request: Request, status_code: int, content: dict) -> JSONResponse:
    content = {**content, "server_now": get_now(request)}
    return JSONResponse(status_code=status_code, content=jsonable_encoder(content))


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
