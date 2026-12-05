"""시험기간 반영(ADR 0004·0031): 운영 모드, 기간 수정, 활성 이용과 충돌하는 단축·삭제 거절."""

from tests.support import ADMIN, kst

PATH = "/admin/exam-periods"
STUDENT = "2026000001"
HEADERS = {"X-Student-No": STUDENT}


def add_period(api, **body) -> dict:
    response = api.client.post(PATH, headers=ADMIN, json=body)
    assert response.status_code == 201, response.json()
    return response.json()["exam_period"]


def register_at(api, when) -> dict:
    api.time.set(when)
    response = api.client.post(
        "/usages", json={"student_no": STUDENT, "name": "김자리", "seat_no": "A-01"}
    )
    assert response.status_code == 201, response.json()
    return response.json()["usage"]


def test_opening_hours_reports_exam_mode_and_period(api):
    add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    body = api.client.get("/opening-hours").json()
    assert body["mode"] == "exam"
    assert body["closes_at"] == "2026-12-05T22:00:00+09:00"
    assert body["exam_periods"] == [
        {"starts_at": "2026-12-02T07:00:00+09:00", "ends_at": "2026-12-05T22:00:00+09:00"}
    ]


def test_upcoming_period_is_listed_while_regular(api):
    add_period(api, start_date="2026-12-14", end_date="2026-12-18")
    body = api.client.get("/opening-hours").json()
    assert body["mode"] == "regular"
    assert body["closes_at"] == "2026-12-02T22:00:00+09:00"
    assert [p["starts_at"] for p in body["exam_periods"]] == ["2026-12-14T07:00:00+09:00"]


def test_finished_period_is_not_listed(api):
    add_period(api, start_date="2026-11-30", end_date="2026-12-01")
    body = api.client.get("/opening-hours").json()
    assert body["mode"] == "regular"
    assert body["exam_periods"] == []


def test_put_replaces_range(api):
    period = add_period(api, start_date="2026-12-14", end_date="2026-12-18")
    response = api.client.put(
        f"{PATH}/{period['id']}",
        headers=ADMIN,
        json={"start_date": "2026-12-15", "end_date": "2026-12-19", "note": "변경"},
    )
    assert response.status_code == 200
    changed = response.json()["exam_period"]
    assert (changed["starts_at"], changed["ends_at"], changed["note"]) == (
        "2026-12-15T07:00:00+09:00",
        "2026-12-19T22:00:00+09:00",
        "변경",
    )


def test_put_overlapping_another_period_is_409(api):
    add_period(api, start_date="2026-12-20", end_date="2026-12-21")
    period = add_period(api, start_date="2026-12-14", end_date="2026-12-18")
    response = api.client.put(
        f"{PATH}/{period['id']}",
        headers=ADMIN,
        json={"start_date": "2026-12-14", "end_date": "2026-12-20"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "EXAM_PERIOD_OVERLAP"


def test_put_missing_period_is_404(api):
    response = api.client.put(
        f"{PATH}/999", headers=ADMIN, json={"start_date": "2026-12-14", "end_date": "2026-12-15"}
    )
    assert response.status_code == 404


def test_delete_is_rejected_while_usage_relies_on_the_period(api):
    period = add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    usage = register_at(api, kst(2026, 12, 2, 21, 0))
    assert usage["ends_at"] == "2026-12-03T01:00:00+09:00"

    response = api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN)
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "EXAM_PERIOD_IN_USE"
    assert body["conflicts"] == 1
    assert body["available_from"] == "2026-12-03T01:00:00+09:00"
    assert "12월 3일 01:00 이후" in body["message"]
    assert len(api.client.get(PATH, headers=ADMIN).json()["exam_periods"]) == 1

    api.client.post(f"/usages/{usage['id']}/return", headers=HEADERS)
    assert api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN).status_code == 200


def test_shortening_below_an_active_end_is_rejected(api):
    period = add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    register_at(api, kst(2026, 12, 2, 21, 0))
    shorter = {"starts_at": "2026-12-02T07:00:00+09:00", "ends_at": "2026-12-02T23:00:00+09:00"}
    response = api.client.put(f"{PATH}/{period['id']}", headers=ADMIN, json=shorter)
    assert response.status_code == 409
    assert response.json()["code"] == "EXAM_PERIOD_IN_USE"
    assert "12월 2일 23:00" in response.json()["message"]


def test_shortening_that_keeps_active_end_open_is_allowed(api):
    period = add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    register_at(api, kst(2026, 12, 2, 21, 0))
    shorter = {"starts_at": "2026-12-02T07:00:00+09:00", "ends_at": "2026-12-03T01:00:00+09:00"}
    response = api.client.put(f"{PATH}/{period['id']}", headers=ADMIN, json=shorter)
    assert response.status_code == 200


def test_usage_within_regular_hours_does_not_block_delete(api):
    period = add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    usage = register_at(api, kst(2026, 12, 2, 14, 0))
    assert usage["ends_at"] == "2026-12-02T18:00:00+09:00"
    assert api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN).status_code == 200


def test_expired_usage_does_not_block_delete(api):
    period = add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    register_at(api, kst(2026, 12, 2, 21, 0))
    api.time.set(kst(2026, 12, 3, 1, 30))  # 정리 작업 전이라도 지난 기록은 먼저 끝낸다.
    assert api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN).status_code == 200
    assert api.client.get("/me/usage", headers=HEADERS).json()["usage"] is None


def test_removing_a_future_period_ignores_current_usage(api):
    add_period(api, start_date="2026-12-02", end_date="2026-12-05")
    future = add_period(api, start_date="2026-12-14", end_date="2026-12-18")
    register_at(api, kst(2026, 12, 2, 21, 0))
    assert api.client.delete(f"{PATH}/{future['id']}", headers=ADMIN).status_code == 200
