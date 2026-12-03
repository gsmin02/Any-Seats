"""시연 시계 API(ADR 0026): DEMO_MODE 전용, 조정 직후 정리 작업(tick) 1회."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from tests.support import FakeTime, kst

STUDENT_NO = "2026000001"
HEADERS = {"X-Student-No": STUDENT_NO}
NO_TICK_WORK = {"ended": 0, "checkin_reminders": 0, "end_reminders": 0}


def register(api, seat_no="A-01"):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": seat_no}
    response = api.client.post("/usages", json=payload)
    assert response.status_code == 201
    return response.json()["usage"]["id"]


def move_clock(api, **body):
    response = api.client.post("/demo/clock", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_advancing_ten_minutes_sends_the_checkin_reminder_at_once(api, db):
    register(api)
    body = move_clock(api, advance_minutes=10)
    assert body == {
        "server_now": "2026-12-02T14:10:00+09:00",
        "offset_seconds": 600,
        "tick": {"ended": 0, "checkin_reminders": 1, "end_reminders": 0},
    }
    listed = api.client.get("/me/notifications", headers=HEADERS).json()["notifications"]
    assert [item["kind"] for item in listed] == ["checkin_reminder", "usage_started"]
    saved = db.execute("SELECT demo_clock_offset FROM library_settings").fetchone()
    assert saved["demo_clock_offset"] == timedelta(minutes=10)


def test_setting_the_clock_to_thirty_minutes_before_the_end_sends_the_end_reminder(api):
    register(api)
    body = move_clock(api, set_to="2026-12-02T17:30:00+09:00")
    assert body["server_now"] == "2026-12-02T17:30:00+09:00"
    assert body["offset_seconds"] == 12600
    assert body["tick"] == {"ended": 0, "checkin_reminders": 0, "end_reminders": 1}


def test_jumping_past_the_end_records_expiry(api):
    register(api)
    body = move_clock(api, set_to="2026-12-02T18:05:00+09:00")
    assert body["tick"] == {"ended": 1, "checkin_reminders": 0, "end_reminders": 0}
    assert api.client.get("/me/usage", headers=HEADERS).json()["usage"] is None


def test_offsets_accumulate_and_the_clock_can_move_back(api):
    move_clock(api, advance_minutes=30)
    body = move_clock(api, advance_minutes=-10)
    assert body["server_now"] == "2026-12-02T14:20:00+09:00"
    assert body["offset_seconds"] == 1200
    assert body["tick"] == NO_TICK_WORK
    assert api.client.get("/health").json()["server_now"] == "2026-12-02T14:20:00+09:00"


def test_simultaneous_moves_all_count(api, db):
    """버튼을 연달아 눌러 요청이 겹쳐도 이동이 빠지지 않고, 저장값과 메모리 시계가 같다."""
    requests = 5
    barrier = threading.Barrier(requests)

    def advance(_):
        barrier.wait()
        return api.client.post("/demo/clock", json={"advance_minutes": 10})

    with ThreadPoolExecutor(max_workers=requests) as executor:
        responses = list(executor.map(advance, range(requests)))
    assert [r.status_code for r in responses] == [200] * requests
    assert api.client.get("/health").json()["server_now"] == "2026-12-02T14:50:00+09:00"
    saved = db.execute("SELECT demo_clock_offset FROM library_settings").fetchone()
    assert saved["demo_clock_offset"] == timedelta(minutes=50)


def test_seat_status_is_refreshed_at_the_new_time(api):
    assert api.client.get("/seats").json()["stale"] is True
    move_clock(api, advance_minutes=10)
    seats = api.client.get("/seats").json()
    assert seats["stale"] is False
    assert seats["status_updated_at"] == "2026-12-02T14:10:00+09:00"


def test_saved_offset_survives_a_restart(api, database_url):
    move_clock(api, advance_minutes=10)
    settings = Settings(database_url=database_url, demo_mode=True, background_jobs=False)
    clock = Clock(demo_mode=True, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with TestClient(create_app(settings, clock)) as client:
        assert client.get("/health").json()["server_now"] == "2026-12-02T14:10:00+09:00"


def test_exactly_one_of_advance_or_set_to_is_required(api):
    for body in [{}, {"advance_minutes": 10, "set_to": "2026-12-02T17:30:00+09:00"}]:
        response = api.client.post("/demo/clock", json=body)
        assert response.status_code == 422
        assert response.json()["code"] == "INVALID_REQUEST"


def test_set_to_needs_a_time_zone(api):
    response = api.client.post("/demo/clock", json={"set_to": "2026-12-02T17:30:00"})
    assert response.status_code == 422


def test_clock_moves_at_most_seven_days_at_a_time(api):
    assert (
        api.client.post("/demo/clock", json={"advance_minutes": 7 * 24 * 60 + 1}).status_code == 422
    )
    response = api.client.post("/demo/clock", json={"set_to": "2062-12-02T14:00:00+09:00"})
    assert response.status_code == 409
    assert response.json()["code"] == "CLOCK_MOVE_TOO_FAR"
    assert api.client.get("/health").json()["server_now"] == "2026-12-02T14:00:00+09:00"
    assert move_clock(api, set_to="2026-12-09T14:00:00+09:00")["offset_seconds"] == 7 * 86400


def test_clock_cannot_move_outside_demo_mode(db, database_url):
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=False)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with TestClient(create_app(settings, clock)) as client:
        response = client.post("/demo/clock", json={"advance_minutes": 10})
        assert response.status_code == 403
        assert response.json()["code"] == "DEMO_MODE_REQUIRED"
        assert response.json()["server_now"] == "2026-12-02T14:00:00+09:00"
        assert client.get("/health").json()["server_now"] == "2026-12-02T14:00:00+09:00"
    saved = db.execute("SELECT demo_clock_offset FROM library_settings").fetchone()
    assert saved["demo_clock_offset"] == timedelta(0)
