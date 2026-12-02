"""테스트 공통 준비: 실제 PostgreSQL에 테스트 전용 데이터베이스를 만들고 초기화 SQL을 적용한다.

TEST_DATABASE_URL은 데이터베이스를 만들 권한이 있는 계정의 접속 주소다.
기본값은 docker compose의 postgres(localhost:5432)를 가리킨다.
"""

import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

REPO_ROOT = Path(__file__).resolve().parents[2]
INIT_DIR = REPO_ROOT / "db" / "init"
ADMIN_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://anyseats:anyseats@localhost:5432/anyseats"
)
MUTABLE_TABLES = "notifications, usages, members, seat_status, exam_periods"


@pytest.fixture(scope="session")
def database_url():
    name = f"anyseats_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    url = make_conninfo(ADMIN_URL, dbname=name)
    with psycopg.connect(url, autocommit=True) as conn:
        for path in sorted(INIT_DIR.glob("*.sql")):
            conn.execute(path.read_text(encoding="utf-8"))
    yield url
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def db(database_url):
    """테스트마다 시드 직후 상태로 되돌린 연결(autocommit)."""
    with psycopg.connect(database_url, autocommit=True, row_factory=dict_row) as conn:
        conn.execute(f"TRUNCATE {MUTABLE_TABLES} RESTART IDENTITY CASCADE")
        conn.execute("DELETE FROM library_settings")
        conn.execute("INSERT INTO library_settings DEFAULT VALUES")
        yield conn
