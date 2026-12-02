"""요청마다 쓰는 공통 의존성."""

from datetime import datetime

from fastapi import Request
from psycopg_pool import ConnectionPool


def get_now(request: Request) -> datetime:
    """요청 하나에서 쓰는 현재 시각. 같은 요청 안에서는 이 값 하나만 쓴다."""
    if not hasattr(request.state, "now"):
        request.state.now = request.app.state.clock.now()
    return request.state.now


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool
