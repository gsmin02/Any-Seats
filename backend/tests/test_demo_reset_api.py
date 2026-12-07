"""시연 데이터 초기화 POST /demo/reset(DEMO_MODE 전용, ADR 0032)."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from tests.support import ADMIN, FakeTime, kst

STUDENT = {"X-Student-No": "2026000001"}


def test_reset_clears_records_and_restores_real_clock(api, db):
    api.client.post(
        "/admin/exam-periods",
        headers=ADMIN,
        json={"start_date": "2026-12-02", "end_date": "2026-12-04"},
    )
    api.client.post(
        "/usages", json={"student_no": "2026000001", "name": "김자리", "seat_no": "A-01"}
    )
    api.client.post("/demo/clock", json={"advance_minutes": 30})
    api.client.app.state.chat.history["2026000001"] = [{"role": "user", "content": "안녕"}]

    response = api.client.post("/demo/reset")
    assert response.status_code == 200
    assert response.json() == {"server_now": "2026-12-02T14:00:00+09:00", "offset_seconds": 0}

    for table in ("members", "usages", "notifications", "exam_periods"):
        assert db.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0
    saved = db.execute("SELECT demo_clock_offset FROM library_settings").fetchone()
    assert saved["demo_clock_offset"] == timedelta(0)
    assert db.execute("SELECT count(*) AS n FROM seats").fetchone()["n"] == 122
    assert len(api.client.app.state.chat.history) == 0
    seats = api.client.get("/seats").json()
    assert seats["stale"] is False
    assert seats["status_updated_at"] == "2026-12-02T14:00:00+09:00"
    assert api.client.get("/me/usage", headers=STUDENT).json()["usage"] is None
    assert api.client.get("/opening-hours").json()["mode"] == "regular"


def test_ids_restart_after_reset(api):
    body = {"student_no": "2026000001", "name": "김자리", "seat_no": "A-01"}
    api.client.post("/usages", json=body)
    api.client.post("/demo/reset")
    assert api.client.post("/usages", json=body).json()["usage"]["id"] == 1


def test_reset_is_refused_outside_demo_mode(db, database_url):
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=False)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    db.execute(
        "INSERT INTO members (student_no, name, created_at) VALUES ('2026000001', '김자리', %s)",
        (kst(2026, 12, 2, 13, 0),),
    )
    with TestClient(create_app(settings, clock)) as client:
        response = client.post("/demo/reset")
    assert response.status_code == 403
    assert response.json()["code"] == "DEMO_MODE_REQUIRED"
    assert db.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 1
