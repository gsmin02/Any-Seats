"""관리자 시험기간 API(ADR 0031): ADMIN_TOKEN 헤더, 날짜 입력, 겹침 409."""

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from tests.support import ADMIN, FakeTime, kst

PATH = "/admin/exam-periods"


def register(api, **body):
    return api.client.post(PATH, headers=ADMIN, json=body)


def test_requires_admin_token(api):
    assert api.client.get(PATH).status_code == 401
    response = api.client.get(PATH, headers={"X-Admin-Token": "wrong"})
    assert response.status_code == 401
    assert response.json()["code"] == "ADMIN_TOKEN_INVALID"


def test_admin_api_is_disabled_without_configured_token(db, database_url):
    settings = Settings(database_url=database_url, background_jobs=False)
    clock = Clock(demo_mode=False, source=FakeTime(kst(2026, 12, 2, 14, 0)))
    with TestClient(create_app(settings, clock)) as client:
        response = client.get(PATH, headers=ADMIN)
    assert response.status_code == 403
    assert response.json()["code"] == "ADMIN_DISABLED"


def test_dates_only_open_from_first_day_07_to_last_day_22(api):
    response = register(api, start_date="2026-12-14", end_date="2026-12-18", note="기말고사")
    assert response.status_code == 201
    period = response.json()["exam_period"]
    assert period["starts_at"] == "2026-12-14T07:00:00+09:00"
    assert period["ends_at"] == "2026-12-18T22:00:00+09:00"
    assert period["note"] == "기말고사"
    assert period["created_at"] == "2026-12-02T14:00:00+09:00"


def test_single_day_period_ends_at_22_of_the_same_day(api):
    period = register(api, start_date="2026-12-14", end_date="2026-12-14").json()["exam_period"]
    assert (period["starts_at"], period["ends_at"]) == (
        "2026-12-14T07:00:00+09:00",
        "2026-12-14T22:00:00+09:00",
    )


def test_exact_times_are_stored_as_given(api):
    response = register(
        api, starts_at="2026-12-03T22:00:00+09:00", ends_at="2026-12-04T08:00:00+09:00"
    )
    assert response.status_code == 201
    assert response.json()["exam_period"]["ends_at"] == "2026-12-04T08:00:00+09:00"


def test_overlapping_period_is_rejected_with_409(api):
    first = register(api, start_date="2026-12-14", end_date="2026-12-18").json()["exam_period"]
    response = register(api, start_date="2026-12-18", end_date="2026-12-20")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "EXAM_PERIOD_OVERLAP"
    assert body["conflicting_id"] == first["id"]
    assert "12월 14일 07:00~12월 18일 22:00" in body["message"]


def test_adjacent_period_is_allowed(api):
    register(api, starts_at="2026-12-14T07:00:00+09:00", ends_at="2026-12-15T07:00:00+09:00")
    response = register(
        api, starts_at="2026-12-15T07:00:00+09:00", ends_at="2026-12-15T22:00:00+09:00"
    )
    assert response.status_code == 201


def test_invalid_ranges_are_422(api):
    assert register(api, start_date="2026-12-18", end_date="2026-12-14").status_code == 422
    assert (
        register(
            api, starts_at="2026-12-14T09:00:00+09:00", ends_at="2026-12-14T09:00:00+09:00"
        ).status_code
        == 422
    )
    assert register(api, start_date="2026-12-14").status_code == 422
    both = register(
        api,
        start_date="2026-12-14",
        end_date="2026-12-15",
        starts_at="2026-12-14T09:00:00+09:00",
        ends_at="2026-12-14T10:00:00+09:00",
    )
    assert both.status_code == 422
    naive = register(api, starts_at="2026-12-14T09:00:00", ends_at="2026-12-14T10:00:00")
    assert naive.status_code == 422


def test_list_in_start_order(api):
    register(api, start_date="2026-12-20", end_date="2026-12-21")
    register(api, start_date="2026-12-14", end_date="2026-12-15")
    body = api.client.get(PATH, headers=ADMIN).json()
    assert [p["starts_at"][:10] for p in body["exam_periods"]] == ["2026-12-14", "2026-12-20"]
    assert body["server_now"] == "2026-12-02T14:00:00+09:00"


def test_delete_returns_removed_period(api):
    period = register(api, start_date="2026-12-14", end_date="2026-12-15").json()["exam_period"]
    response = api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN)
    assert response.status_code == 200
    assert response.json()["exam_period"]["id"] == period["id"]
    assert api.client.get(PATH, headers=ADMIN).json()["exam_periods"] == []
    missing = api.client.delete(f"{PATH}/{period['id']}", headers=ADMIN)
    assert missing.status_code == 404
    assert missing.json()["code"] == "EXAM_PERIOD_NOT_FOUND"
