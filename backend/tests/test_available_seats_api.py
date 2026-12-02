"""GET /seats/available: 창가·콘센트·칸막이 조건으로 빈자리 최대 3개."""

from tests.support import kst, set_seat_status

OBSERVED = kst(2026, 12, 2, 14, 0)
# A-01·A-07·C-01·C-05: 창가+콘센트, A-02: 창가만, B-01: 콘센트+칸막이
AVAILABLE = {"A-01", "A-02", "A-07", "B-01", "C-01", "C-05"}


def find(api, **params):
    response = api.client.get("/seats/available", params=params)
    assert response.status_code == 200
    return response.json()


def seat_nos(body):
    return [seat["seat_no"] for seat in body["seats"]]


def test_window_and_outlet_returns_first_three_of_four_matches(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    body = find(api, window="true", outlet="true")
    assert seat_nos(body) == ["A-01", "A-07", "C-01"]
    assert body["matched_count"] == 4
    assert body["conditions"] == {"window": True, "outlet": True, "partition": None}


def test_partition_true_requires_partition(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    assert seat_nos(find(api, partition="true")) == ["B-01"]


def test_condition_false_excludes_seats_with_that_attribute(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    assert seat_nos(find(api, outlet="false")) == ["A-02"]
    assert find(api, partition="false")["matched_count"] == 5


def test_without_conditions_returns_first_three_available(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    body = find(api)
    assert seat_nos(body) == ["A-01", "A-02", "A-07"]
    assert body["matched_count"] == 6


def test_occupied_seats_are_never_recommended(api, db):
    set_seat_status(db, {"C-06"}, OBSERVED)
    assert seat_nos(find(api, window="true", outlet="true")) == ["C-06"]


def test_limit_is_at_most_three(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    assert seat_nos(find(api, limit=1)) == ["A-01"]
    assert api.client.get("/seats/available", params={"limit": 4}).status_code == 422


def test_fresh_status_has_no_warning(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    api.time.set(kst(2026, 12, 2, 14, 0, 30))
    body = find(api)
    assert body["stale"] is False
    assert body["warning"] is None
    assert body["status_updated_at"] == "2026-12-02T14:00:00+09:00"


def test_stale_status_comes_with_warning(api, db):
    set_seat_status(db, AVAILABLE, OBSERVED)
    api.time.set(kst(2026, 12, 2, 14, 2, 0))
    body = find(api)
    assert body["stale"] is True
    assert body["warning"]
    assert seat_nos(body) == ["A-01", "A-02", "A-07"]


def test_status_never_read_recommends_nothing_with_warning(api):
    body = find(api)
    assert body["seats"] == []
    assert body["stale"] is True
    assert body["warning"]
