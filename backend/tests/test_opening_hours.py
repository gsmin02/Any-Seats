"""운영 시간과 첫 폐관 계산(ADR 0004). 평시 07:00~22:00."""

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.domain.opening_hours import Interval, first_closing, next_opening
from app.domain.policy import load_policy
from app.main import create_app
from tests.support import DEFAULT_POLICY, FakeTime, kst


def test_first_closing_during_regular_hours_is_22():
    assert first_closing(kst(2026, 12, 2, 14, 0), DEFAULT_POLICY, []) == kst(2026, 12, 2, 22, 0)


def test_open_from_exactly_07():
    assert first_closing(kst(2026, 12, 2, 7, 0), DEFAULT_POLICY, []) == kst(2026, 12, 2, 22, 0)


def test_closed_before_07():
    assert first_closing(kst(2026, 12, 2, 6, 59), DEFAULT_POLICY, []) is None


def test_closed_from_exactly_22():
    assert first_closing(kst(2026, 12, 2, 22, 0), DEFAULT_POLICY, []) is None


def test_next_opening_after_closing_is_next_day_07():
    assert next_opening(kst(2026, 12, 2, 22, 30), DEFAULT_POLICY, []) == kst(2026, 12, 3, 7, 0)


def test_next_opening_before_07_is_same_day():
    assert next_opening(kst(2026, 12, 2, 5, 0), DEFAULT_POLICY, []) == kst(2026, 12, 2, 7, 0)


def test_exam_period_joins_regular_hours_into_one_open_interval():
    # 시험기간 구간을 합칠 자리: 등록 기능은 STEP 3, 계산은 같은 함수가 맡는다.
    exam = Interval(kst(2026, 12, 2, 7, 0), kst(2026, 12, 5, 22, 0))
    assert first_closing(kst(2026, 12, 2, 21, 0), DEFAULT_POLICY, [exam]) == kst(2026, 12, 5, 22, 0)


def test_policy_is_loaded_from_library_settings(db):
    assert load_policy(db) == DEFAULT_POLICY


def get_opening_hours(database_url, now):
    settings = Settings(database_url=database_url, demo_mode=False, background_jobs=False)
    clock = Clock(demo_mode=False, source=FakeTime(now))
    with TestClient(create_app(settings, clock)) as client:
        return client.get("/opening-hours")


def test_opening_hours_api_while_open(db, database_url):
    response = get_opening_hours(database_url, kst(2026, 12, 2, 14, 0))
    assert response.status_code == 200
    assert response.json() == {
        "server_now": "2026-12-02T14:00:00+09:00",
        "is_open": True,
        "closes_at": "2026-12-02T22:00:00+09:00",
        "next_opens_at": None,
        "regular_hours": {"open": "07:00", "close": "22:00"},
        "mode": "regular",
        "exam_periods": [],
    }


def test_opening_hours_api_while_closed(db, database_url):
    body = get_opening_hours(database_url, kst(2026, 12, 2, 23, 0)).json()
    assert body["is_open"] is False
    assert body["closes_at"] is None
    assert body["next_opens_at"] == "2026-12-03T07:00:00+09:00"
