"""'배정 완료'(POST /usages)와 내 이용 조회(GET /me/usage)."""

from tests.support import kst, set_seat_status

STUDENT_NO = "2026000001"


def register(api, seat_no="A-01", **overrides):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": seat_no, **overrides}
    return api.client.post("/usages", json=payload)


def my_usage(api, student_no=STUDENT_NO):
    response = api.client.get("/me/usage", headers={"X-Student-No": student_no})
    assert response.status_code == 200
    return response.json()


def usage_row(db, usage_id=1):
    return db.execute(
        "SELECT status, end_reason, ended_at FROM usages WHERE id = %s", (usage_id,)
    ).fetchone()


def test_register_records_four_hour_usage(api):
    response = register(api)
    assert response.status_code == 201
    assert response.json() == {
        "server_now": "2026-12-02T14:00:00+09:00",
        "usage": {
            "id": 1,
            "seat_no": "A-01",
            "status": "ACTIVE",
            "started_at": "2026-12-02T14:00:00+09:00",
            "ends_at": "2026-12-02T18:00:00+09:00",
            "checkin_deadline": "2026-12-02T14:20:00+09:00",
            "extension_count": 0,
            "ended_at": None,
            "end_reason": None,
        },
        "shortened": False,
    }


def test_register_at_1930_ends_at_closing(api):
    api.time.set(kst(2026, 12, 2, 19, 30))
    usage = register(api).json()["usage"]
    assert usage["ends_at"] == "2026-12-02T22:00:00+09:00"
    assert usage["checkin_deadline"] == "2026-12-02T19:50:00+09:00"


def test_register_records_member_and_started_notification(api, db):
    register(api)
    member = db.execute("SELECT id, student_no, name FROM members").fetchone()
    assert member == {"id": 1, "student_no": STUDENT_NO, "name": "김자리"}
    notification = db.execute(
        "SELECT member_id, usage_id, kind, event_key, read_at FROM notifications"
    ).fetchone()
    assert notification == {
        "member_id": 1,
        "usage_id": 1,
        "kind": "usage_started",
        "event_key": "usage:1:started",
        "read_at": None,
    }


def test_shortened_usage_is_explained_in_started_notification(api, db):
    api.time.set(kst(2026, 12, 2, 19, 30))
    register(api)
    body = db.execute("SELECT body FROM notifications").fetchone()["body"]
    assert "22:00" in body
    assert "폐관" in body


def test_second_registration_while_active_is_rejected(api, db):
    register(api)
    response = register(api, seat_no="B-01")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "ACTIVE_USAGE_EXISTS"
    assert body["message"]
    assert body["server_now"] == "2026-12-02T14:00:00+09:00"
    assert db.execute("SELECT count(*) AS n FROM usages").fetchone()["n"] == 1


def test_name_follows_last_accepted_registration(api, db):
    usage_id = register(api).json()["usage"]["id"]
    api.client.post(f"/usages/{usage_id}/return", headers={"X-Student-No": STUDENT_NO})
    assert register(api, seat_no="B-01", name="김바뀜").status_code == 201
    assert db.execute("SELECT name FROM members").fetchone()["name"] == "김바뀜"


def test_rejected_registration_keeps_member_name(api, db):
    register(api)
    assert register(api, seat_no="B-01", name="김오타").status_code == 409
    assert db.execute("SELECT name FROM members").fetchone()["name"] == "김자리"


def test_rejected_registration_creates_no_member(api, db):
    api.time.set(kst(2026, 12, 2, 23, 0))
    assert register(api).status_code == 409
    assert register(api, seat_no="Z-99").status_code == 404
    assert db.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 0


def test_registration_after_previous_usage_expired_succeeds_without_tick(api, db):
    register(api)
    api.time.set(kst(2026, 12, 2, 18, 0))
    assert register(api, seat_no="B-01").status_code == 201
    assert usage_row(db, 1) == {
        "status": "ENDED",
        "end_reason": "EXPIRED",
        "ended_at": kst(2026, 12, 2, 18, 0),
    }


def test_registration_while_closed_is_rejected_with_next_opening(api):
    api.time.set(kst(2026, 12, 2, 23, 0))
    response = register(api)
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "LIBRARY_CLOSED"
    assert body["next_opens_at"] == "2026-12-03T07:00:00+09:00"


def test_unknown_seat_is_not_found(api):
    response = register(api, seat_no="Z-99")
    assert response.status_code == 404
    assert response.json()["code"] == "SEAT_NOT_FOUND"


def test_disabled_seat_is_rejected(api, db):
    db.execute("UPDATE seats SET enabled = false WHERE seat_no = 'A-01'")
    response = register(api)
    assert response.status_code == 409
    assert response.json()["code"] == "SEAT_DISABLED"


def test_invalid_student_no_is_rejected_in_common_error_format(api):
    response = register(api, student_no="12345")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "INVALID_REQUEST"
    assert body["server_now"] == "2026-12-02T14:00:00+09:00"


def test_blank_name_is_rejected(api):
    assert register(api, name="   ").status_code == 422


def test_my_usage_is_null_before_registering(api):
    assert my_usage(api) == {"server_now": "2026-12-02T14:00:00+09:00", "usage": None}


def test_my_usage_returns_active_usage(api):
    register(api)
    usage = my_usage(api)["usage"]
    assert (usage["id"], usage["seat_no"], usage["status"]) == (1, "A-01", "ACTIVE")


def test_my_usage_shows_only_own_usage(api):
    register(api)
    assert my_usage(api, student_no="2026000002")["usage"] is None


def test_my_usage_ends_expired_usage_without_tick(api, db):
    register(api)
    api.time.set(kst(2026, 12, 2, 17, 59, 59))
    assert my_usage(api)["usage"]["status"] == "ACTIVE"
    api.time.set(kst(2026, 12, 2, 18, 0))
    assert my_usage(api)["usage"] is None
    assert usage_row(db)["end_reason"] == "EXPIRED"


def test_usage_ending_at_closing_is_recorded_as_closed(api, db):
    api.time.set(kst(2026, 12, 2, 19, 30))
    register(api)
    api.time.set(kst(2026, 12, 2, 22, 5))
    assert my_usage(api)["usage"] is None
    assert usage_row(db) == {
        "status": "ENDED",
        "end_reason": "CLOSED",
        "ended_at": kst(2026, 12, 2, 22, 0),
    }
    ended = db.execute(
        "SELECT kind, event_key FROM notifications WHERE kind = 'usage_ended'"
    ).fetchall()
    assert ended == [{"kind": "usage_ended", "event_key": "usage:1:ended"}]


def test_my_usage_requires_student_no_header(api):
    response = api.client.get("/me/usage")
    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_REQUEST"


def test_rejection_shows_existing_usage_and_how_to_register_again(api):
    register(api)
    body = register(api, seat_no="B-01").json()
    assert body["usage"] == {"id": 1, "seat_no": "A-01", "ends_at": "2026-12-02T18:00:00+09:00"}
    assert body["message"] == (
        "이미 A-01석 이용 기록이 있습니다(종료 18:00). "
        "학교 앱에서 반납한 뒤 '반납 완료'를 누르고 다시 등록해 주세요."
    )


def test_registration_reports_shortened_end_before_closing(api):
    assert register(api).json()["shortened"] is False
    api.client.post("/demo/reset")
    api.time.set(kst(2026, 12, 2, 19, 30))
    body = register(api).json()
    assert body["shortened"] is True
    assert body["usage"]["ends_at"] == "2026-12-02T22:00:00+09:00"


def test_seat_recorded_by_another_student_is_rejected_with_alternatives(api, db):
    set_seat_status(db, {"A-07", "C-01", "B-01"}, kst(2026, 12, 2, 14, 0))
    assert register(api).status_code == 201
    response = register(api, student_no="2026000002")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "SEAT_ALREADY_ASSIGNED"
    # A-01은 창가·콘센트 좌석이므로 같은 속성의 빈자리부터 추천한다.
    assert body["alternatives"] == ["A-07", "C-01"]
    assert db.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 1


def test_alternatives_skip_seats_other_students_recorded(api, db):
    set_seat_status(db, {"A-07", "C-01", "B-01"}, kst(2026, 12, 2, 14, 0))
    assert register(api).status_code == 201
    # 센서에는 아직 빈자리지만 다른 학생이 이미 기록한 좌석
    assert register(api, student_no="2026000003", seat_no="A-07").status_code == 201
    body = register(api, student_no="2026000002").json()
    assert body["alternatives"] == ["C-01"]


def test_seat_whose_previous_usage_expired_can_be_recorded_again(api):
    register(api)
    api.time.set(kst(2026, 12, 2, 18, 1))  # 정리 작업 전이라도 만료된 기록은 먼저 끝낸다.
    assert register(api, student_no="2026000002").status_code == 201


def test_registering_the_same_seat_again_reports_own_usage(api):
    register(api)
    body = register(api).json()
    assert body["code"] == "ACTIVE_USAGE_EXISTS"
    assert body["usage"]["seat_no"] == "A-01"
