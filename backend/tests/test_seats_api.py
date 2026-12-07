"""GET /seats: 배치도와 잔여석 요약."""

from tests.support import kst, set_seat_status

OBSERVED = kst(2026, 12, 2, 14, 0)


def get_seats(api):
    response = api.client.get("/seats")
    assert response.status_code == 200
    return response.json()


def seat(body, seat_no):
    return next(s for s in body["seats"] if s["seat_no"] == seat_no)


def test_seats_lists_all_seats_with_attributes_and_status(api, db):
    set_seat_status(db, {"A-01", "A-02", "B-01"}, OBSERVED)
    api.time.set(kst(2026, 12, 2, 14, 0, 10))
    body = get_seats(api)
    assert len(body["seats"]) == 122
    assert seat(body, "A-01") == {
        "seat_no": "A-01",
        "zone": "A",
        "row": 1,
        "col": 1,
        "window": True,
        "outlet": True,
        "partition": False,
        "status": "available",
    }
    assert seat(body, "A-03")["status"] == "occupied"


def test_seats_summary_counts_available_seats_by_attribute(api, db):
    set_seat_status(db, {"A-01", "A-02", "B-01"}, OBSERVED)
    assert get_seats(api)["summary"] == {
        "total": 122,
        "available": 3,
        "available_window": 2,
        "available_outlet": 2,
        "available_partition": 1,
    }


def test_seats_reports_status_time_and_freshness(api, db):
    set_seat_status(db, {"A-01"}, OBSERVED)
    api.time.set(kst(2026, 12, 2, 14, 0, 10))
    fresh = get_seats(api)
    assert fresh["status_updated_at"] == "2026-12-02T14:00:00+09:00"
    assert fresh["stale"] is False
    assert fresh["server_now"] == "2026-12-02T14:00:10+09:00"

    api.time.set(kst(2026, 12, 2, 14, 1, 1))
    assert get_seats(api)["stale"] is True


def test_seats_never_read_are_unknown_and_stale(api):
    body = get_seats(api)
    assert {s["status"] for s in body["seats"]} == {"unknown"}
    assert body["status_updated_at"] is None
    assert body["stale"] is True
    assert body["summary"]["available"] == 0


def test_disabled_seat_with_old_status_does_not_make_status_stale(api, db):
    set_seat_status(db, {"A-02"}, OBSERVED)
    db.execute("UPDATE seats SET enabled = false WHERE seat_no = 'A-01'")
    db.execute(
        """
        UPDATE seat_status SET observed_at = %s
        WHERE seat_id = (SELECT id FROM seats WHERE seat_no = 'A-01')
        """,
        (kst(2026, 12, 2, 13, 0),),
    )
    api.time.set(kst(2026, 12, 2, 14, 0, 10))
    body = get_seats(api)
    assert body["stale"] is False
    assert body["status_updated_at"] == "2026-12-02T14:00:00+09:00"


def test_seat_without_status_is_unknown_while_others_stay_fresh(api, db):
    set_seat_status(db, {"A-02"}, OBSERVED)
    db.execute(
        "DELETE FROM seat_status WHERE seat_id = (SELECT id FROM seats WHERE seat_no = 'A-01')"
    )
    api.time.set(kst(2026, 12, 2, 14, 0, 10))
    body = get_seats(api)
    assert seat(body, "A-01")["status"] == "unknown"
    assert body["stale"] is False


def test_disabled_seat_is_not_available(api, db):
    db.execute("UPDATE seats SET enabled = false WHERE seat_no = 'A-01'")
    set_seat_status(db, {"A-01", "A-02"}, OBSERVED)
    body = get_seats(api)
    assert seat(body, "A-01")["status"] == "disabled"
    assert body["summary"]["available"] == 1
