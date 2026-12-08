"""알림 조회와 읽음 처리(ADR 0009·0025): 목록, 효력 판정, 배지 수."""

from tests.support import kst

STUDENT_NO = "2026000001"
HEADERS = {"X-Student-No": STUDENT_NO}


def register(api, seat_no="31"):
    payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": seat_no}
    response = api.client.post("/usages", json=payload)
    assert response.status_code == 201
    return response.json()["usage"]["id"]


def notifications(api, student_no=STUDENT_NO):
    response = api.client.get("/me/notifications", headers={"X-Student-No": student_no})
    assert response.status_code == 200
    return response.json()


def by_kind(body):
    return {item["kind"]: item for item in body["notifications"]}


def test_registration_leaves_one_unread_notification(api):
    register(api)
    body = notifications(api)
    assert body["server_now"] == "2026-12-02T14:00:00+09:00"
    assert body["unread_count"] == 1
    [item] = body["notifications"]
    assert item["kind"] == "usage_started"
    assert item["title"] == "배정 완료를 기록했습니다"
    assert item["body"].startswith("31번 · 18:00까지 이용")
    assert item["created_at"] == "2026-12-02T14:00:00+09:00"
    assert (item["reference_at"], item["read_at"], item["valid"]) == (None, None, True)


def test_notifications_are_listed_newest_first(api):
    register(api)
    api.tick_at(kst(2026, 12, 2, 14, 10))
    kinds = [item["kind"] for item in notifications(api)["notifications"]]
    assert kinds == ["checkin_reminder", "usage_started"]


def test_end_reminder_superseded_by_extension_leaves_the_badge(api):
    usage_id = register(api)
    api.tick_at(kst(2026, 12, 2, 17, 30))
    assert api.client.post(f"/usages/{usage_id}/extend", headers=HEADERS).status_code == 200
    body = notifications(api)
    items = by_kind(body)
    assert items["end_reminder"]["reference_at"] == "2026-12-02T18:00:00+09:00"
    assert items["end_reminder"]["valid"] is False
    assert items["usage_extended"]["valid"] is True
    assert body["unread_count"] == 2


def test_new_end_reminder_after_extension_is_in_effect(api):
    usage_id = register(api)
    api.tick_at(kst(2026, 12, 2, 17, 30))
    api.client.post(f"/usages/{usage_id}/extend", headers=HEADERS)
    api.tick_at(kst(2026, 12, 2, 19, 30))
    body = notifications(api)
    reminders = [
        (item["reference_at"], item["valid"])
        for item in body["notifications"]
        if item["kind"] == "end_reminder"
    ]
    assert reminders == [
        ("2026-12-02T20:00:00+09:00", True),
        ("2026-12-02T18:00:00+09:00", False),
    ]
    assert body["unread_count"] == 3


def test_checkin_reminder_loses_effect_after_the_deadline(api):
    register(api)
    api.tick_at(kst(2026, 12, 2, 14, 10))
    body = notifications(api)
    assert by_kind(body)["checkin_reminder"]["valid"] is True
    assert body["unread_count"] == 2
    api.time.set(kst(2026, 12, 2, 14, 20))
    body = notifications(api)
    assert by_kind(body)["checkin_reminder"]["valid"] is False
    assert body["unread_count"] == 1


def test_reminders_lose_effect_when_the_usage_ends(api):
    usage_id = register(api)
    api.tick_at(kst(2026, 12, 2, 14, 10))
    api.time.set(kst(2026, 12, 2, 14, 15))
    assert api.client.post(f"/usages/{usage_id}/return", headers=HEADERS).status_code == 200
    body = notifications(api)
    items = by_kind(body)
    assert items["checkin_reminder"]["valid"] is False
    assert items["usage_ended"]["valid"] is True
    assert body["unread_count"] == 2


def test_listing_records_expiry_without_waiting_for_the_tick(api):
    register(api)
    api.time.set(kst(2026, 12, 2, 18, 0))
    kinds = [item["kind"] for item in notifications(api)["notifications"]]
    assert kinds == ["usage_ended", "usage_started"]


def test_student_without_records_has_no_notifications(api):
    register(api)
    assert notifications(api, student_no="2026000002") == {
        "server_now": "2026-12-02T14:00:00+09:00",
        "unread_count": 0,
        "notifications": [],
    }


def test_mark_one_notification_as_read(api):
    register(api)
    api.tick_at(kst(2026, 12, 2, 14, 10))
    response = api.client.patch("/me/notifications/1/read", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["notification"]["id"] == 1
    assert body["notification"]["read_at"] == "2026-12-02T14:10:00+09:00"
    assert body["unread_count"] == 1

    api.time.set(kst(2026, 12, 2, 14, 12))
    again = api.client.patch("/me/notifications/1/read", headers=HEADERS).json()
    assert again["notification"]["read_at"] == "2026-12-02T14:10:00+09:00"


def test_others_notification_cannot_be_marked_as_read(api, db):
    register(api)
    other = {"X-Student-No": "2026000002"}
    # 기록이 없는 학번과 다른 기록이 있는 학번 모두 남의 알림을 읽음 처리할 수 없다.
    assert api.client.patch("/me/notifications/1/read", headers=other).status_code == 404
    payload = {"student_no": "2026000002", "name": "이좌석", "seat_no": "1"}
    assert api.client.post("/usages", json=payload).status_code == 201
    response = api.client.patch("/me/notifications/1/read", headers=other)
    assert response.status_code == 404
    assert response.json()["code"] == "NOTIFICATION_NOT_FOUND"
    assert db.execute("SELECT read_at FROM notifications WHERE id = 1").fetchone() == {
        "read_at": None
    }


def test_mark_all_notifications_as_read(api):
    register(api)
    api.tick_at(kst(2026, 12, 2, 14, 10))
    response = api.client.post("/me/notifications/read-all", headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {
        "server_now": "2026-12-02T14:10:00+09:00",
        "updated": 2,
        "unread_count": 0,
    }
    assert all(item["read_at"] for item in notifications(api)["notifications"])


def test_badge_counts_only_notifications_in_the_list(api, db):
    """목록(최근 50건)에 없는 오래된 알림은 배지에 넣지 않는다. 눌러도 찾을 수 없기 때문이다."""
    register(api)
    db.execute(
        """
        INSERT INTO notifications (member_id, usage_id, kind, title, body, event_key, created_at)
        SELECT 1, 1, 'usage_started', '예전 알림', '본문', 'old:' || i, %s
        FROM generate_series(1, 54) AS i
        """,
        (kst(2026, 12, 2, 14, 0),),
    )
    db.execute("UPDATE notifications SET read_at = %s WHERE id > 5", (kst(2026, 12, 2, 14, 0),))
    body = notifications(api)
    assert len(body["notifications"]) == 50
    assert body["unread_count"] == 0


def test_notifications_require_student_no_header(api):
    assert api.client.get("/me/notifications").status_code == 422
