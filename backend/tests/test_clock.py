"""서버 공통 시계(ADR 0007)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.clock import Clock, DemoModeRequired
from app.config import Settings
from app.main import create_app
from tests.support import FakeTime, kst


def test_now_is_source_time_in_seoul():
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    now = clock.now()
    assert now == kst(2026, 12, 2, 14, 0)
    assert now.utcoffset() == timedelta(hours=9)


def test_demo_offset_moves_now():
    clock = Clock(demo_mode=True, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    clock.set_offset(timedelta(minutes=10))
    assert clock.now() == kst(2026, 12, 2, 14, 10)


def test_offset_cannot_change_outside_demo_mode():
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with pytest.raises(DemoModeRequired):
        clock.set_offset(timedelta(minutes=10))
    assert clock.now() == kst(2026, 12, 2, 14, 0)


def make_client(database_url, *, demo_mode, now):
    settings = Settings(database_url=database_url, demo_mode=demo_mode, background_jobs=False)
    clock = Clock(demo_mode=demo_mode, source=FakeTime(now))
    return TestClient(create_app(settings, clock))


def test_health_reports_server_now(db, database_url):
    with make_client(database_url, demo_mode=False, now=kst(2026, 12, 2, 14, 0)) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["server_now"] == "2026-12-02T14:00:00+09:00"


def test_saved_demo_offset_is_restored_on_startup(db, database_url):
    db.execute("UPDATE library_settings SET demo_clock_offset = interval '10 minutes'")
    with make_client(database_url, demo_mode=True, now=kst(2026, 12, 2, 14, 0)) as client:
        assert client.get("/health").json()["server_now"] == "2026-12-02T14:10:00+09:00"


def test_app_rejects_clock_whose_demo_mode_differs_from_settings(database_url):
    settings = Settings(database_url=database_url, demo_mode=True, background_jobs=False)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with pytest.raises(ValueError):
        create_app(settings, clock)


def test_saved_demo_offset_is_ignored_outside_demo_mode(db, database_url):
    db.execute("UPDATE library_settings SET demo_clock_offset = interval '10 minutes'")
    with make_client(database_url, demo_mode=False, now=kst(2026, 12, 2, 14, 0)) as client:
        assert client.get("/health").json()["server_now"] == "2026-12-02T14:00:00+09:00"
