"""'반납 완료'(POST /usages/{id}/return)."""

from tests.support import kst

STUDENT_NO = "2026000001"


def register(api, seat_no="A-01"):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": seat_no}
    response = api.client.post("/usages", json=payload)
    assert response.status_code == 201
    return response.json()["usage"]["id"]


def give_back(api, usage_id, student_no=STUDENT_NO):
    return api.client.post(f"/usages/{usage_id}/return", headers={"X-Student-No": student_no})


def test_return_ends_usage_at_that_moment(api, db):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 15, 30))
    response = give_back(api, usage_id)
    assert response.status_code == 200
    usage = response.json()["usage"]
    assert (usage["status"], usage["end_reason"], usage["ended_at"]) == (
        "ENDED",
        "RETURNED",
        "2026-12-02T15:30:00+09:00",
    )
    ended = db.execute(
        "SELECT event_key, title FROM notifications WHERE kind = 'usage_ended'"
    ).fetchone()
    assert ended["event_key"] == f"usage:{usage_id}:ended"
    assert "반납" in ended["title"]


def test_after_return_there_is_no_active_usage_and_a_new_one_can_start(api):
    usage_id = register(api)
    give_back(api, usage_id)
    headers = {"X-Student-No": STUDENT_NO}
    assert api.client.get("/me/usage", headers=headers).json()["usage"] is None
    assert register(api, seat_no="B-01") == usage_id + 1


def test_returning_twice_is_rejected(api):
    usage_id = register(api)
    give_back(api, usage_id)
    response = give_back(api, usage_id)
    assert response.status_code == 409
    assert response.json()["code"] == "NOT_ACTIVE"


def test_returning_after_the_end_keeps_the_expiry_record(api, db):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 18, 30))
    response = give_back(api, usage_id)
    assert response.status_code == 409
    assert response.json()["code"] == "NOT_ACTIVE"
    row = db.execute("SELECT end_reason, ended_at FROM usages").fetchone()
    assert row == {"end_reason": "EXPIRED", "ended_at": kst(2026, 12, 2, 18, 0)}


def test_other_students_usage_cannot_be_returned(api):
    usage_id = register(api)
    response = give_back(api, usage_id, student_no="2026000002")
    assert response.status_code == 404
    assert response.json()["code"] == "USAGE_NOT_FOUND"
