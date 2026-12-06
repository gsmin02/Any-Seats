"""API가 돌려주는 오류. 응답 형식은 {code, message, ...추가 정보, server_now}다(docs/api.md)."""


class ApiError(Exception):
    status_code = 400

    def __init__(self, code: str, message: str, **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        self.extra = extra


class RuleViolation(ApiError):
    """이용 규칙 위반. 409와 사람이 읽을 수 있는 사유로 돌려준다(ADR 0015)."""

    status_code = 409


class NotFound(ApiError):
    status_code = 404


class Unauthorized(ApiError):
    status_code = 401


class Forbidden(ApiError):
    status_code = 403
