"""테스트 공통 준비: 실제 PostgreSQL에 테스트 전용 데이터베이스를 만들고 초기화 SQL을 적용한다.

TEST_DATABASE_URL은 데이터베이스를 만들 권한이 있는 계정의 접속 주소다.
기본값은 docker compose의 postgres(localhost:5432)를 가리킨다.
"""

import os
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from tests.support import ADMIN_TOKEN, ApiHarness, FakeTime, kst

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
        conn.execute("UPDATE seats SET enabled = true")
        conn.execute("DELETE FROM library_settings")
        conn.execute("INSERT INTO library_settings DEFAULT VALUES")
        yield conn


@pytest.fixture
def api(db, database_url):
    """시연 모드 앱(주기 작업 없음)과 손으로 움직이는 시각. 처음 시각은 2026-12-02 14:00."""
    fake_time = FakeTime(kst(2026, 12, 2, 14, 0))
    settings = Settings(
        database_url=database_url,
        demo_mode=True,
        background_jobs=False,
        admin_token=ADMIN_TOKEN,
    )
    clock = Clock(demo_mode=True, source=fake_time)
    with TestClient(create_app(settings, clock)) as client:
        yield ApiHarness(client=client, time=fake_time)
