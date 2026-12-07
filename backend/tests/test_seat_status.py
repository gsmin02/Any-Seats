"""좌석 현황 읽기 어댑터와 주기 갱신(ADR 0005)."""

import asyncio
import threading
import time
from datetime import timedelta

from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from app.background import run_periodically
from app.clock import Clock
from app.config import Settings
from app.db import create_pool
from app.main import create_app
from app.services.seat_status import MockSeatStatusProvider, is_stale, refresh_seat_status
from tests.support import FakeTime, kst

T = kst(2026, 12, 2, 14, 0)


def open_pool(database_url) -> ConnectionPool:
    pool = create_pool(database_url)
    pool.open(wait=True)
    return pool


def start_usage(db, seat_no, *, student_no, started_at, ends_at):
    member_id = db.execute(
        "INSERT INTO members (student_no, name, created_at) VALUES (%s, '김자리', %s) RETURNING id",
        (student_no, started_at),
    ).fetchone()["id"]
    db.execute(
        """
        INSERT INTO usages (member_id, seat_id, started_at, ends_at, checkin_deadline,
                            created_at, updated_at)
        SELECT %(m)s, id, %(s)s, %(e)s, %(s)s + interval '20 minutes', %(s)s, %(s)s
        FROM seats WHERE seat_no = %(seat)s
        """,
        {"m": member_id, "s": started_at, "e": ends_at, "seat": seat_no},
    )


def test_refresh_stores_status_of_all_seats_with_observed_time(db, database_url):
    with open_pool(database_url) as pool:
        refresh_seat_status(pool, MockSeatStatusProvider(pool), T)
    row = db.execute(
        "SELECT count(*) AS n, min(observed_at) AS a, max(observed_at) AS b FROM seat_status"
    )
    stats = row.fetchone()
    assert (stats["n"], stats["a"], stats["b"]) == (122, T, T)


class StaticProvider:
    """정해 둔 현황을 그대로 돌려주는 학교 시스템 대역."""

    def __init__(self, statuses: dict[str, bool]):
        self._statuses = statuses

    def read(self, now):
        return dict(self._statuses)


def test_refresh_clears_status_of_seats_the_provider_did_not_report(db, database_url):
    seat_nos = [row["seat_no"] for row in db.execute("SELECT seat_no FROM seats")]
    with open_pool(database_url) as pool:
        refresh_seat_status(pool, StaticProvider(dict.fromkeys(seat_nos, False)), T)
        partial = {seat_no: False for seat_no in seat_nos if seat_no != "A-01"}
        refresh_seat_status(pool, StaticProvider(partial), T + timedelta(seconds=30))
    missing = db.execute(
        """
        SELECT s.seat_no FROM seats s LEFT JOIN seat_status st ON st.seat_id = s.id
        WHERE st.seat_id IS NULL
        """
    ).fetchall()
    assert [row["seat_no"] for row in missing] == ["A-01"]


def test_mock_status_is_fixed_for_same_time(db, database_url):
    with open_pool(database_url) as pool:
        provider = MockSeatStatusProvider(pool)
        assert provider.read(T) == provider.read(T)


def test_mock_status_changes_as_clock_moves(db, database_url):
    with open_pool(database_url) as pool:
        provider = MockSeatStatusProvider(pool)
        assert provider.read(T) != provider.read(T + timedelta(hours=3))


def test_mock_marks_seat_of_active_usage_as_occupied(db, database_url):
    with open_pool(database_url) as pool:
        provider = MockSeatStatusProvider(pool)
        free_seat = next(
            seat for seat, occupied in sorted(provider.read(T).items()) if not occupied
        )
        start_usage(
            db, free_seat, student_no="2026000001", started_at=T, ends_at=T + timedelta(hours=4)
        )
        assert provider.read(T)[free_seat] is True


def test_mock_ignores_usage_whose_time_is_over(db, database_url):
    with open_pool(database_url) as pool:
        provider = MockSeatStatusProvider(pool)
        free_seat = next(
            seat for seat, occupied in sorted(provider.read(T).items()) if not occupied
        )
        start_usage(
            db, free_seat, student_no="2026000001", started_at=T - timedelta(hours=4), ends_at=T
        )
        assert provider.read(T)[free_seat] is False


def test_status_older_than_60_seconds_is_stale():
    assert is_stale(T, T + timedelta(seconds=60)) is False
    assert is_stale(T, T + timedelta(seconds=61)) is True


def test_status_never_read_is_stale():
    assert is_stale(None, T) is True


def test_app_refreshes_seat_status_on_startup(db, database_url):
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=True)
    clock = Clock(demo_mode=False, source=FakeTime(T))
    with TestClient(create_app(settings, clock)):
        for _ in range(50):
            count = db.execute("SELECT count(*) AS n FROM seat_status").fetchone()["n"]
            if count == 122:
                break
            time.sleep(0.05)
    assert count == 122


def test_periodic_job_keeps_running_after_a_failure():
    calls = []

    def job():
        calls.append(len(calls))
        if len(calls) == 1:
            raise RuntimeError("첫 실행 실패")

    async def scenario():
        stop = asyncio.Event()
        task = asyncio.create_task(run_periodically(0.01, job, "테스트 작업", stop))
        await asyncio.sleep(0.1)
        stop.set()
        await task

    asyncio.run(scenario())
    assert len(calls) >= 2


def test_stopping_waits_for_the_job_in_progress():
    started = threading.Event()
    finished = []

    def job():
        started.set()
        time.sleep(0.2)
        finished.append(True)

    async def scenario():
        stop = asyncio.Event()
        task = asyncio.create_task(run_periodically(10, job, "느린 작업", stop))
        await asyncio.to_thread(started.wait)
        stop.set()
        await task
        return list(finished)

    assert asyncio.run(scenario()) == [True]
