"""등록 동시성(ADR 0006): 같은 학번의 '배정 완료' 10건이 동시에 와도 1건만 기록된다."""

import threading
from concurrent.futures import ThreadPoolExecutor

STUDENT_NO = "2026000001"
REQUESTS = 10
ROUNDS = 3


def register_all_at_once(api):
    """좌석은 서로 다르게, 학번은 같게 해서 10건을 한꺼번에 보낸다."""
    barrier = threading.Barrier(REQUESTS)

    def register(i):
        payload = {"student_no": STUDENT_NO, "name": "김자리", "seat_no": f"A-{i + 1:02d}"}
        barrier.wait()
        return api.client.post("/usages", json=payload)

    with ThreadPoolExecutor(max_workers=REQUESTS) as executor:
        return list(executor.map(register, range(REQUESTS)))


def test_only_one_of_ten_simultaneous_registrations_succeeds(api, db):
    for _ in range(ROUNDS):
        responses = register_all_at_once(api)
        assert sorted(r.status_code for r in responses) == [201] + [409] * (REQUESTS - 1)
        assert {r.json()["code"] for r in responses if r.status_code == 409} == {
            "ACTIVE_USAGE_EXISTS"
        }
        winner = next(r for r in responses if r.status_code == 201).json()["usage"]["id"]
        returned = api.client.post(f"/usages/{winner}/return", headers={"X-Student-No": STUDENT_NO})
        assert returned.status_code == 200

    counts = db.execute(
        """
        SELECT (SELECT count(*) FROM members) AS members,
               (SELECT count(*) FROM usages) AS usages,
               (SELECT count(*) FROM notifications WHERE kind = 'usage_started') AS started
        """
    ).fetchone()
    assert counts == {"members": 1, "usages": ROUNDS, "started": ROUNDS}
