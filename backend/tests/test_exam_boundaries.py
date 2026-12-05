"""운영 시간 경계(ADR 0004): 실제 API로 등록한 시험기간과 평소 개방이 만나는 시각들.

발표 v4 규칙표의 예시(19:30 → 22:00, 시험기간 21:00 → 다음 날 01:00, 마지막 날 20:00 → 22:00)와
첫날·마지막 날, 자정, 평소 개방과 이어지는 특별개방을 확인한다.
"""

import pytest

from tests.support import ADMIN, kst

STUDENT = "2026000001"
HEADERS = {"X-Student-No": STUDENT}


@pytest.fixture
def exam(api):
    """12월 3일(목)~12월 5일(토) 시험기간: 3일 07:00 ~ 5일 22:00 연속 개방."""
    response = api.client.post(
        "/admin/exam-periods",
        headers=ADMIN,
        json={"start_date": "2026-12-03", "end_date": "2026-12-05"},
    )
    assert response.status_code == 201
    return response.json()["exam_period"]


def register_at(api, when):
    api.time.set(when)
    return api.client.post(
        "/usages", json={"student_no": STUDENT, "name": "김자리", "seat_no": "A-01"}
    )


def ends_at(api, when) -> str:
    response = register_at(api, when)
    assert response.status_code == 201, response.json()
    return response.json()["usage"]["ends_at"]


def hours_at(api, when) -> dict:
    api.time.set(when)
    return api.client.get("/opening-hours").json()


def test_regular_1930_is_shortened_to_22(api):
    response = register_at(api, kst(2026, 12, 2, 19, 30))
    usage = response.json()["usage"]
    assert usage["ends_at"] == "2026-12-02T22:00:00+09:00"
    notice = api.client.get("/me/notifications", headers=HEADERS).json()["notifications"][0]
    assert "폐관 시각에 맞춰 이용 시간이 짧아졌습니다" in notice["body"]


def test_exam_2100_runs_past_midnight_to_0100(api, exam):
    assert ends_at(api, kst(2026, 12, 3, 21, 0)) == "2026-12-04T01:00:00+09:00"


def test_exam_last_day_2000_is_shortened_to_22(api, exam):
    assert ends_at(api, kst(2026, 12, 5, 20, 0)) == "2026-12-05T22:00:00+09:00"


def test_day_before_exam_closes_at_regular_22(api, exam):
    assert ends_at(api, kst(2026, 12, 2, 21, 0)) == "2026-12-02T22:00:00+09:00"
    body = hours_at(api, kst(2026, 12, 2, 22, 0))
    assert body["is_open"] is False
    assert body["next_opens_at"] == "2026-12-03T07:00:00+09:00"


def test_first_day_opens_at_07_not_midnight(api, exam):
    early = register_at(api, kst(2026, 12, 3, 6, 30))
    assert early.status_code == 409
    assert early.json()["code"] == "LIBRARY_CLOSED"
    assert early.json()["next_opens_at"] == "2026-12-03T07:00:00+09:00"
    body = hours_at(api, kst(2026, 12, 3, 7, 0))
    assert (body["mode"], body["closes_at"]) == ("exam", "2026-12-05T22:00:00+09:00")


def test_last_day_closes_at_22_and_reopens_next_morning(api, exam):
    body = hours_at(api, kst(2026, 12, 5, 21, 59))
    assert (body["mode"], body["closes_at"]) == ("exam", "2026-12-05T22:00:00+09:00")
    after = hours_at(api, kst(2026, 12, 5, 22, 0))
    assert (after["is_open"], after["mode"]) == (False, "regular")
    assert after["next_opens_at"] == "2026-12-06T07:00:00+09:00"


@pytest.mark.parametrize(
    ("when", "expected"),
    [
        (kst(2026, 12, 3, 23, 30), "2026-12-04T03:30:00+09:00"),
        (kst(2026, 12, 4, 0, 0), "2026-12-04T04:00:00+09:00"),
        (kst(2026, 12, 4, 23, 59), "2026-12-05T03:59:00+09:00"),
    ],
)
def test_registration_around_midnight_during_exam(api, exam, when, expected):
    assert ends_at(api, when) == expected


def test_midnight_reminders_and_extension_during_exam(api, exam):
    usage = register_at(api, kst(2026, 12, 3, 23, 55)).json()["usage"]
    assert usage["checkin_deadline"] == "2026-12-04T00:15:00+09:00"
    assert api.tick_at(kst(2026, 12, 4, 0, 5)).checkin_reminders == 1
    assert api.tick_at(kst(2026, 12, 4, 3, 25)).end_reminders == 1
    response = api.client.post(f"/usages/{usage['id']}/extend", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["usage"]["ends_at"] == "2026-12-04T05:55:00+09:00"


def test_usage_ending_on_last_day_22_is_closed_not_expired(api, exam):
    register_at(api, kst(2026, 12, 5, 20, 0))
    assert api.tick_at(kst(2026, 12, 5, 22, 0)).ended == 1
    notices = api.client.get("/me/notifications", headers=HEADERS).json()["notifications"]
    assert notices[0]["title"] == "폐관으로 이용이 끝났습니다"


def test_usage_ending_at_0100_during_exam_is_expired(api, exam):
    register_at(api, kst(2026, 12, 3, 21, 0))
    assert api.tick_at(kst(2026, 12, 4, 1, 0)).ended == 1
    notices = api.client.get("/me/notifications", headers=HEADERS).json()["notifications"]
    assert notices[0]["title"] == "이용 시간이 끝났습니다"


def test_extension_beyond_last_day_22_is_rejected(api, exam):
    usage = register_at(api, kst(2026, 12, 5, 17, 0)).json()["usage"]
    assert usage["ends_at"] == "2026-12-05T21:00:00+09:00"
    api.time.set(kst(2026, 12, 5, 20, 30))
    response = api.client.post(f"/usages/{usage['id']}/extend", headers=HEADERS)
    assert response.status_code == 409
    assert response.json()["code"] == "EXCEEDS_CLOSING"
    assert response.json()["closes_at"] == "2026-12-05T22:00:00+09:00"


def special_opening(api, starts_at: str, ends_at: str) -> None:
    response = api.client.post(
        "/admin/exam-periods", headers=ADMIN, json={"starts_at": starts_at, "ends_at": ends_at}
    )
    assert response.status_code == 201


def test_special_opening_joined_to_next_regular_day(api):
    # 22:00~다음 날 08:00 특별개방은 앞뒤 평소 개방과 이어져 다음 날 22:00까지 한 구간이다.
    special_opening(api, "2026-12-02T22:00:00+09:00", "2026-12-03T08:00:00+09:00")
    assert ends_at(api, kst(2026, 12, 2, 21, 0)) == "2026-12-03T01:00:00+09:00"
    body = hours_at(api, kst(2026, 12, 3, 2, 0))
    assert (body["is_open"], body["closes_at"]) == (True, "2026-12-03T22:00:00+09:00")


def test_special_opening_with_gap_before_next_morning(api):
    # 22:00~02:00 특별개방은 다음 날 07:00과 떨어져 있어 02:00이 첫 폐관이다.
    special_opening(api, "2026-12-02T22:00:00+09:00", "2026-12-03T02:00:00+09:00")
    assert ends_at(api, kst(2026, 12, 2, 23, 0)) == "2026-12-03T02:00:00+09:00"
    body = hours_at(api, kst(2026, 12, 3, 2, 0))
    assert (body["is_open"], body["next_opens_at"]) == (False, "2026-12-03T07:00:00+09:00")


def test_special_opening_starting_after_a_gap_is_separate(api):
    # 23:00에 시작하는 특별개방은 22:00 폐관과 이어지지 않는다.
    special_opening(api, "2026-12-02T23:00:00+09:00", "2026-12-03T03:00:00+09:00")
    assert ends_at(api, kst(2026, 12, 2, 21, 0)) == "2026-12-02T22:00:00+09:00"
    body = hours_at(api, kst(2026, 12, 2, 22, 30))
    assert (body["is_open"], body["next_opens_at"]) == (False, "2026-12-02T23:00:00+09:00")
