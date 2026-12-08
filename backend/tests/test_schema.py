"""초기화 SQL의 제약과 시드를 실제 PostgreSQL에서 확인한다."""

from datetime import UTC, datetime, timedelta

import psycopg
import pytest

T0 = datetime(2026, 12, 2, 5, 0, tzinfo=UTC)  # 2026-12-02 14:00 KST


def insert_member(db, student_no="2026000001", name="김자리"):
    row = db.execute(
        "INSERT INTO members (student_no, name, created_at) VALUES (%s, %s, %s) RETURNING id",
        (student_no, name, T0),
    ).fetchone()
    return row["id"]


def insert_usage(db, member_id, seat_id=1):
    row = db.execute(
        """
        INSERT INTO usages (member_id, seat_id, started_at, ends_at, checkin_deadline,
                            created_at, updated_at)
        VALUES (%(m)s, %(s)s, %(t)s, %(t)s + interval '4 hours', %(t)s + interval '20 minutes',
                %(t)s, %(t)s)
        RETURNING id
        """,
        {"m": member_id, "s": seat_id, "t": T0},
    ).fetchone()
    return row["id"]


def insert_exam_period(db, starts_at, ends_at):
    db.execute(
        "INSERT INTO exam_periods (starts_at, ends_at, created_at) VALUES (%s, %s, %s)",
        (starts_at, ends_at, T0),
    )


def insert_notification(db, member_id, event_key):
    db.execute(
        """
        INSERT INTO notifications (member_id, kind, title, body, event_key, created_at)
        VALUES (%s, 'usage_started', '제목', '내용', %s, %s)
        """,
        (member_id, event_key, T0),
    )


def test_seed_has_190_seats_numbered_like_the_school_app(db):
    rows = db.execute("SELECT seat_no FROM seats ORDER BY seat_no::integer").fetchall()
    numbers = [int(r["seat_no"]) for r in rows]
    assert len(numbers) == 190
    assert set(range(1, 195)) - set(numbers) == {179, 180, 189, 190}


def test_seed_seat_attribute_counts(db):
    row = db.execute(
        """
        SELECT count(*) FILTER (WHERE is_window) AS window,
               count(*) FILTER (WHERE has_outlet) AS outlet,
               count(*) FILTER (WHERE has_partition) AS partition
        FROM seats
        """
    ).fetchone()
    assert (row["window"], row["outlet"], row["partition"]) == (32, 190, 0)


def test_seed_window_seats_are_the_four_edge_rows(db):
    rows = db.execute("SELECT seat_no FROM seats WHERE is_window").fetchall()
    expected = [*range(31, 49), *range(99, 113)]
    assert sorted(int(r["seat_no"]) for r in rows) == expected


def test_seed_positions_follow_the_school_app_map(db):
    rows = db.execute(
        "SELECT seat_no, pos_x, pos_y FROM seats WHERE seat_no IN ('31', '42', '112', '105')"
    ).fetchall()
    position = {r["seat_no"]: (r["pos_x"], r["pos_y"]) for r in rows}
    # 31~42는 맨 아래 가로 줄(왼쪽에서 오른쪽), 112~105는 맨 위 가로 줄(오른쪽 번호가 작다)
    assert position["31"][1] == position["42"][1] and position["31"][0] < position["42"][0]
    assert position["112"][1] == position["105"][1] and position["112"][0] < position["105"][0]
    assert position["112"][1] < position["31"][1]


def test_seat_no_must_be_a_number(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("INSERT INTO seats (seat_no, pos_x, pos_y) VALUES ('A-01', 1, 1)")


def test_seed_has_single_library_settings_row(db):
    assert db.execute("SELECT count(*) AS n FROM library_settings").fetchone()["n"] == 1
    with pytest.raises(psycopg.errors.IntegrityError):
        db.execute("INSERT INTO library_settings (id) VALUES (2)")


def test_regular_close_cannot_be_24_00(db):
    # Python time은 24:00을 표현하지 못하므로 설정에 들어오면 운영 시간 계산이 깨진다.
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("UPDATE library_settings SET regular_close = '24:00'")


def test_member_cannot_have_two_active_usages(db):
    member_id = insert_member(db)
    insert_usage(db, member_id, seat_id=1)
    with pytest.raises(psycopg.errors.UniqueViolation):
        insert_usage(db, member_id, seat_id=2)


def test_member_can_start_again_after_usage_ended(db):
    member_id = insert_member(db)
    usage_id = insert_usage(db, member_id)
    db.execute(
        "UPDATE usages SET status = 'ENDED', ended_at = %s, end_reason = 'RETURNED' WHERE id = %s",
        (T0 + timedelta(hours=1), usage_id),
    )
    insert_usage(db, member_id)
    count = db.execute("SELECT count(*) AS n FROM usages WHERE member_id = %s", (member_id,))
    assert count.fetchone()["n"] == 2


def test_ended_usage_requires_end_reason(db):
    member_id = insert_member(db)
    usage_id = insert_usage(db, member_id)
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "UPDATE usages SET status = 'ENDED', ended_at = %s WHERE id = %s",
            (T0 + timedelta(hours=1), usage_id),
        )


def test_student_no_must_be_ten_digits(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_member(db, student_no="12345")


def test_exam_periods_cannot_overlap(db):
    insert_exam_period(db, T0, T0 + timedelta(days=2))
    with pytest.raises(psycopg.errors.ExclusionViolation):
        insert_exam_period(db, T0 + timedelta(days=1), T0 + timedelta(days=3))


def test_adjacent_exam_periods_are_allowed(db):
    insert_exam_period(db, T0, T0 + timedelta(days=1))
    insert_exam_period(db, T0 + timedelta(days=1), T0 + timedelta(days=2))
    assert db.execute("SELECT count(*) AS n FROM exam_periods").fetchone()["n"] == 2


def test_notification_event_key_is_unique(db):
    member_id = insert_member(db)
    insert_notification(db, member_id, "usage:1:started")
    with pytest.raises(psycopg.errors.UniqueViolation):
        insert_notification(db, member_id, "usage:1:started")
