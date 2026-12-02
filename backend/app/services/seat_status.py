"""좌석 현황 읽기 어댑터와 주기 갱신(ADR 0005).

학교 시스템은 읽기만 한다. 실제 현황을 읽을 수 있게 되면 SeatStatusProvider 구현만 바꾼다.
"""

import random
from datetime import datetime, timedelta
from typing import Protocol

from psycopg_pool import ConnectionPool

from app.clock import SEOUL

REFRESH_INTERVAL_SECONDS = 30
STALE_AFTER = timedelta(seconds=60)


class SeatStatusProvider(Protocol):
    def read(self, now: datetime) -> dict[str, bool]:
        """좌석 번호 → 사용 중 여부."""
        ...


def _occupancy_rate(now: datetime) -> float:
    """시간대별 모의 점유율."""
    hour = now.astimezone(SEOUL).hour
    if 7 <= hour < 9:
        return 0.3
    if 9 <= hour < 12:
        return 0.55
    if 12 <= hour < 18:
        return 0.7
    if 18 <= hour < 22:
        return 0.5
    return 0.15


class MockSeatStatusProvider:
    """시연용 모의 현황.

    좌석마다 시작 시점이 다른 1시간 단위로 점유 여부를 고정 시드 난수로 정하므로,
    같은 시각에는 항상 같은 결과가 나오고 공통 시계가 움직이면 조금씩 바뀐다.
    활성 이용 기록의 좌석은 '이용 중'으로 반영한다(학교 시스템이 배정을 반영하는 것을 흉내).
    """

    SLOT_SECONDS = 3600

    def __init__(self, pool: ConnectionPool, seed: int = 2026):
        self._pool = pool
        self._seed = seed

    def read(self, now: datetime) -> dict[str, bool]:
        with self._pool.connection() as conn:
            seat_nos = [row["seat_no"] for row in conn.execute("SELECT seat_no FROM seats")]
            assigned = {
                row["seat_no"]
                for row in conn.execute(
                    """
                    SELECT s.seat_no
                    FROM usages u JOIN seats s ON s.id = u.seat_id
                    WHERE u.status = 'ACTIVE' AND u.ends_at > %s
                    """,
                    (now,),
                )
            }
        rate = _occupancy_rate(now)
        return {
            seat_no: seat_no in assigned or self._randomly_occupied(seat_no, now, rate)
            for seat_no in seat_nos
        }

    def _randomly_occupied(self, seat_no: str, now: datetime, rate: float) -> bool:
        phase = self._unit(f"phase:{seat_no}") * self.SLOT_SECONDS
        slot = int((now.timestamp() - phase) // self.SLOT_SECONDS)
        return self._unit(f"{seat_no}:{slot}") < rate

    def _unit(self, key: str) -> float:
        return random.Random(f"{self._seed}:{key}").random()


def refresh_seat_status(pool: ConnectionPool, provider: SeatStatusProvider, now: datetime) -> None:
    """현황을 읽어 갱신 시각과 함께 저장한다.

    이번에 보고되지 않은 좌석은 오래된 값이 남지 않도록 현황을 지워 unknown으로 둔다.
    """
    statuses = provider.read(now)
    seat_nos = list(statuses)
    params = {"now": now, "seat_nos": seat_nos, "occupied": [statuses[s] for s in seat_nos]}
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO seat_status (seat_id, occupied, observed_at)
            SELECT s.id, x.occupied, %(now)s
            FROM unnest(%(seat_nos)s::text[], %(occupied)s::boolean[]) AS x (seat_no, occupied)
            JOIN seats s ON s.seat_no = x.seat_no
            ON CONFLICT (seat_id) DO UPDATE
            SET occupied = EXCLUDED.occupied, observed_at = EXCLUDED.observed_at
            """,
            params,
        )
        conn.execute(
            """
            DELETE FROM seat_status st USING seats s
            WHERE st.seat_id = s.id AND NOT (s.seat_no = ANY (%(seat_nos)s::text[]))
            """,
            params,
        )


def is_stale(observed_at: datetime | None, now: datetime) -> bool:
    """갱신한 지 60초가 넘었거나 한 번도 읽지 못한 현황."""
    return observed_at is None or now - observed_at > STALE_AFTER


def stale_warning(observed_at: datetime | None, now: datetime) -> str | None:
    """오래된 현황에 붙이는 안내 문구. 신선하면 None."""
    if observed_at is None:
        return "좌석 현황을 아직 읽지 못했습니다. 학교 좌석 앱에서 빈자리를 확인해 주세요."
    if not is_stale(observed_at, now):
        return None
    minutes = int((now - observed_at).total_seconds() // 60)
    return f"좌석 현황이 {minutes}분 전 정보입니다. 학교 좌석 앱에서 빈자리를 다시 확인해 주세요."
