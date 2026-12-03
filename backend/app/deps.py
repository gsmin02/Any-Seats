"""요청마다 쓰는 공통 의존성."""

from datetime import datetime
from typing import Annotated

from fastapi import Header, Request
from psycopg_pool import ConnectionPool

STUDENT_NO_PATTERN = r"^[0-9]{10}$"

# 학번 간이 식별(ADR 0014). /me/* 와 이용 기록 변경 요청이 이 헤더로 학생을 구분한다.
StudentNo = Annotated[str, Header(alias="X-Student-No", pattern=STUDENT_NO_PATTERN)]


def get_now(request: Request) -> datetime:
    """요청 하나에서 쓰는 현재 시각. 같은 요청 안에서는 이 값 하나만 쓴다."""
    if not hasattr(request.state, "now"):
        request.state.now = request.app.state.clock.now()
    return request.state.now


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool
