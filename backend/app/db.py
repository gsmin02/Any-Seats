"""PostgreSQL 연결 풀."""

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.clock import SEOUL


def create_pool(database_url: str) -> ConnectionPool:
    # 세션 시간대를 공통 시계와 맞춰 timestamptz를 서울 시각으로 읽는다.
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=10,
        kwargs={"row_factory": dict_row, "options": f"-c timezone={SEOUL.key}"},
        open=False,
    )
