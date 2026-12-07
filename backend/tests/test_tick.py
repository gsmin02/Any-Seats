"""정리 작업(tick, ADR 0008·0025): 입실 확인 알림, 종료 예고, 만료·폐관 종료."""

import time

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from app.services.tick import TickResult
from tests.support import FakeTime, kst

STUDENT_NO = "2026000001"
HEADERS = {"X-Student-No": STUDENT_NO}


def register(api, seat_no="A-01"):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": seat_no}
    response = api.client.post("/usages", json=payload)
    assert response.status_code == 201
    return response.json()["usage"]["id"]


def reminders(db, kind):
    return db.execute(
        """
        SELECT event_key, title, body, reference_at FROM notifications
        WHERE kind = %s ORDER BY id
        """,
        (kind,),
    ).fetchall()


def test_checkin_reminder_is_sent_ten_minutes_after_registration(api, db):
    usage_id = register(api)
    assert api.tick_at(kst(2026, 12, 2, 14, 9, 59)).checkin_reminders == 0
    assert api.tick_at(kst(2026, 12, 2, 14, 10)).checkin_reminders == 1
    [reminder] = reminders(db, "checkin_reminder")
    assert reminder["event_key"] == f"usage:{usage_id}:checkin_reminder"
    assert reminder["reference_at"] == kst(2026, 12, 2, 14, 20)
    assert "14:20" in reminder["body"]
    assert "반납 완료" in reminder["body"]


def test_checkin_reminder_is_skipped_once_the_deadline_has_passed(api, db):
    register(api)
    assert api.tick_at(kst(2026, 12, 2, 14, 20)).checkin_reminders == 0
    assert reminders(db, "checkin_reminder") == []


def test_end_reminder_is_sent_thirty_minutes_before_the_end(api, db):
    usage_id = register(api)
    assert api.tick_at(kst(2026, 12, 2, 17, 29, 59)).end_reminders == 0
    assert api.tick_at(kst(2026, 12, 2, 17, 30)).end_reminders == 1
    [reminder] = reminders(db, "end_reminder")
    assert reminder["event_key"] == f"usage:{usage_id}:end_reminder:0"
    assert reminder["reference_at"] == kst(2026, 12, 2, 18, 0)
    assert "18:00" in reminder["title"]
    assert "연장 완료" in reminder["body"]


def test_end_reminder_explains_when_extension_is_impossible(api, db):
    api.time.set(kst(2026, 12, 2, 19, 30))
    register(api)
    api.tick_at(kst(2026, 12, 2, 21, 30))
    [reminder] = reminders(db, "end_reminder")
    assert "늘어나는 시간이 없습니다" in reminder["body"]
    assert "반납 완료" in reminder["body"]


def test_extension_brings_a_new_end_reminder_for_the_new_end(api, db):
    usage_id = register(api)
    api.tick_at(kst(2026, 12, 2, 17, 30))
    extended = api.client.post(f"/usages/{usage_id}/extend", headers=HEADERS)
    assert extended.status_code == 200
    assert api.tick_at(kst(2026, 12, 2, 19, 29)).end_reminders == 0
    assert api.tick_at(kst(2026, 12, 2, 19, 30)).end_reminders == 1
    keys = [(r["event_key"], r["reference_at"]) for r in reminders(db, "end_reminder")]
    assert keys == [
        (f"usage:{usage_id}:end_reminder:0", kst(2026, 12, 2, 18, 0)),
        (f"usage:{usage_id}:end_reminder:1", kst(2026, 12, 2, 20, 0)),
    ]


def test_tick_ends_due_usages_as_expired_or_closed(api, db):
    register(api, seat_no="A-01")
    assert api.tick_at(kst(2026, 12, 2, 18, 0)).ended == 1
    api.time.set(kst(2026, 12, 2, 19, 30))
    api.client.post(
        "/usages", json={"student_no": "2026000002", "name": "이좌석", "seat_no": "B-01"}
    )
    assert api.tick_at(kst(2026, 12, 2, 22, 0)).ended == 1
    rows = db.execute("SELECT end_reason, ended_at FROM usages ORDER BY id").fetchall()
    assert rows == [
        {"end_reason": "EXPIRED", "ended_at": kst(2026, 12, 2, 18, 0)},
        {"end_reason": "CLOSED", "ended_at": kst(2026, 12, 2, 22, 0)},
    ]


def test_no_reminders_for_a_usage_that_already_ended(api, db):
    register(api)
    result = api.tick_at(kst(2026, 12, 2, 18, 5))
    assert result == TickResult(ended=1, checkin_reminders=0, end_reminders=0)
    assert reminders(db, "end_reminder") == []


def test_tick_is_idempotent(api, db):
    register(api)
    for when in [kst(2026, 12, 2, 14, 10), kst(2026, 12, 2, 17, 30), kst(2026, 12, 2, 18, 0)]:
        first = api.tick_at(when)
        assert first != TickResult(ended=0, checkin_reminders=0, end_reminders=0)
        count = db.execute("SELECT count(*) AS n FROM notifications").fetchone()["n"]
        assert api.tick_at(when) == TickResult(ended=0, checkin_reminders=0, end_reminders=0)
        assert db.execute("SELECT count(*) AS n FROM notifications").fetchone()["n"] == count
    kinds = [row["kind"] for row in db.execute("SELECT kind FROM notifications ORDER BY id")]
    assert kinds == ["usage_started", "checkin_reminder", "end_reminder", "usage_ended"]


def test_app_runs_the_tick_in_the_background(api, db, database_url):
    register(api)
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=True)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 18, 0)))
    with TestClient(create_app(settings, clock)):
        for _ in range(50):
            status = db.execute("SELECT status FROM usages").fetchone()["status"]
            if status == "ENDED":
                break
            time.sleep(0.05)
    assert status == "ENDED"


def test_app_schedules_the_tick_every_ten_seconds(monkeypatch, database_url):
    # 화면 폴링 10초와 합쳐 시간형 알림을 30초 안에 보여 주기 위한 주기다(ADR 0036).
    scheduled = {}

    async def record(interval_seconds, job, name, stop):
        scheduled[name] = interval_seconds

    monkeypatch.setattr("app.main.run_periodically", record)
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=True)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with TestClient(create_app(settings, clock)):
        pass
    assert scheduled["정리 작업"] == 10
