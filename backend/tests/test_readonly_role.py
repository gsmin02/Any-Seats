"""STEP 2 조회 도구용 읽기 전용 계정은 필요한 뷰만 읽고 아무것도 쓸 수 없어야 한다.

역할은 클러스터 단위 객체라 anyseats_reader의 비밀번호를 바꾸면 테스트 DB를 지워도 남는다.
그래서 anyseats_reader 권한을 물려받는 임시 로그인 역할로 접속하고 끝나면 지운다.
"""

import uuid
from contextlib import contextmanager

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo


@contextmanager
def reader_connection(db, database_url):
    role = f"anyseats_reader_test_{uuid.uuid4().hex[:8]}"
    password = uuid.uuid4().hex
    db.execute(
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE anyseats_reader").format(
            sql.Identifier(role), sql.Literal(password)
        )
    )
    try:
        url = make_conninfo(database_url, user=role, password=password)
        with psycopg.connect(url, autocommit=True) as conn:
            yield conn
    finally:
        db.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


@pytest.fixture
def reader(db, database_url):
    with reader_connection(db, database_url) as conn:
        yield conn


def reader_password_hash(db):
    row = db.execute("SELECT rolpassword FROM pg_authid WHERE rolname = 'anyseats_reader'")
    return row.fetchone()["rolpassword"]


def test_reader_tests_leave_reader_password_unchanged(db, database_url):
    before = reader_password_hash(db)
    with reader_connection(db, database_url) as conn:
        conn.execute("SELECT count(*) FROM v_seat_availability").fetchone()
    assert reader_password_hash(db) == before


@pytest.mark.parametrize(
    "view", ["v_seat_availability", "v_member_usage", "v_library_settings", "v_exam_periods"]
)
def test_reader_can_select_views(reader, view):
    reader.execute(f"SELECT * FROM {view}").fetchall()


def test_reader_sees_all_seats_through_view(reader):
    assert reader.execute("SELECT count(*) FROM v_seat_availability").fetchone()[0] == 122


@pytest.mark.parametrize("table", ["members", "usages", "notifications", "seats"])
def test_reader_cannot_select_base_tables(reader, table):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        reader.execute(f"SELECT * FROM {table}")


def test_reader_cannot_write_through_views(reader):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        reader.execute("UPDATE v_library_settings SET regular_close = '23:00'")


def test_reader_cannot_insert_into_tables(reader):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        reader.execute(
            "INSERT INTO members (student_no, name, created_at) "
            "VALUES ('2026000009', '읽기전용', '2026-12-02T05:00:00Z')"
        )
