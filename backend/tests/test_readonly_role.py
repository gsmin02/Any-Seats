"""STEP 2 조회 도구용 읽기 전용 계정은 필요한 뷰만 읽고 아무것도 쓸 수 없어야 한다."""

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

READER = "anyseats_reader"
READER_PASSWORD = "reader-test-password"


@pytest.fixture
def reader(db, database_url):
    db.execute(f"ALTER ROLE {READER} PASSWORD '{READER_PASSWORD}'")
    url = make_conninfo(database_url, user=READER, password=READER_PASSWORD)
    with psycopg.connect(url, autocommit=True) as conn:
        yield conn


@pytest.mark.parametrize(
    "view", ["v_seat_availability", "v_member_usage", "v_library_settings", "v_exam_periods"]
)
def test_reader_can_select_views(reader, view):
    reader.execute(f"SELECT * FROM {view}").fetchall()


def test_reader_sees_all_seats_through_view(reader):
    assert reader.execute("SELECT count(*) FROM v_seat_availability").fetchone()[0] == 80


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
