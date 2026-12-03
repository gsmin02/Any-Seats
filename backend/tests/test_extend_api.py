"""'연장 완료'(POST /usages/{id}/extend)."""

from tests.support import kst

STUDENT_NO = "2026000001"


def register(api):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": "A-01"}
    response = api.client.post("/usages", json=payload)
    assert response.status_code == 201
    return response.json()["usage"]["id"]


def extend(api, usage_id, student_no=STUDENT_NO):
    return api.client.post(f"/usages/{usage_id}/extend", headers={"X-Student-No": student_no})


def test_extension_moves_end_and_counts(api, db):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 17, 0))
    response = extend(api, usage_id)
    assert response.status_code == 200
    usage = response.json()["usage"]
    assert usage["ends_at"] == "2026-12-02T20:00:00+09:00"
    assert usage["extension_count"] == 1
    extended = db.execute(
        "SELECT event_key FROM notifications WHERE kind = 'usage_extended'"
    ).fetchall()
    assert extended == [{"event_key": f"usage:{usage_id}:extended:1"}]


def test_too_early_extension_is_409_with_time_it_becomes_possible(api):
    usage_id = register(api)
    response = extend(api, usage_id)
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "TOO_EARLY"
    assert body["available_from"] == "2026-12-02T17:00:00+09:00"
    assert "17:00" in body["message"]


def test_third_extension_is_rejected(api):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 17, 0))
    assert extend(api, usage_id).status_code == 200
    api.time.set(kst(2026, 12, 2, 19, 0))
    assert extend(api, usage_id).json()["usage"]["ends_at"] == "2026-12-02T22:00:00+09:00"
    api.time.set(kst(2026, 12, 2, 21, 0))
    response = extend(api, usage_id)
    assert response.status_code == 409
    assert response.json()["code"] == "EXTENSION_LIMIT"


def test_extension_of_usage_already_ending_at_closing_is_rejected(api):
    api.time.set(kst(2026, 12, 2, 19, 30))
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 21, 30))
    response = extend(api, usage_id)
    assert response.status_code == 409
    assert response.json()["code"] == "NO_EXTRA_TIME"


def test_expired_usage_cannot_be_extended_even_before_tick(api):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 18, 0))
    response = extend(api, usage_id)
    assert response.status_code == 409
    assert response.json()["code"] == "NOT_ACTIVE"


def test_other_students_usage_is_not_found(api):
    usage_id = register(api)
    api.time.set(kst(2026, 12, 2, 17, 0))
    response = extend(api, usage_id, student_no="2026000002")
    assert response.status_code == 404
    assert response.json()["code"] == "USAGE_NOT_FOUND"


def test_unknown_usage_is_not_found(api):
    register(api)
    response = extend(api, 999)
    assert response.status_code == 404
    assert response.json()["code"] == "USAGE_NOT_FOUND"


def test_extension_requires_student_no_header(api):
    usage_id = register(api)
    assert api.client.post(f"/usages/{usage_id}/extend").status_code == 422
