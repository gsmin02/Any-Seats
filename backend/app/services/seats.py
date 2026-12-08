"""좌석 속성과 마지막으로 읽은 현황."""

from dataclasses import dataclass
from datetime import datetime

import psycopg


@dataclass(frozen=True)
class SeatState:
    seat_no: str
    x: int  # 학교 앱 배치도의 좌석 중심 좌표(px)
    y: int
    window: bool
    outlet: bool
    partition: bool
    status: str  # available, occupied, unknown(현황 없음), disabled(사용 중지)
    observed_at: datetime | None

    @property
    def available(self) -> bool:
        return self.status == "available"


def _status(enabled: bool, occupied: bool | None) -> str:
    if not enabled:
        return "disabled"
    if occupied is None:
        return "unknown"
    return "occupied" if occupied else "available"


def load_seats(conn: psycopg.Connection) -> list[SeatState]:
    rows = conn.execute(
        """
        SELECT seat_no, pos_x, pos_y, is_window, has_outlet,
               has_partition, enabled, occupied, observed_at
        FROM v_seat_availability
        ORDER BY seat_no::integer
        """
    ).fetchall()
    return [
        SeatState(
            seat_no=row["seat_no"],
            x=row["pos_x"],
            y=row["pos_y"],
            window=row["is_window"],
            outlet=row["has_outlet"],
            partition=row["has_partition"],
            status=_status(row["enabled"], row["occupied"]),
            observed_at=row["observed_at"],
        )
        for row in rows
    ]


def find_available(
    seats: list[SeatState],
    *,
    window: bool | None,
    outlet: bool | None,
    partition: bool | None,
) -> list[SeatState]:
    """조건에 맞는 빈자리(좌석 번호 순).

    조건이 None이면 따지지 않고, False면 그 속성이 없어야 한다.
    """
    wanted = {"window": window, "outlet": outlet, "partition": partition}
    return [
        seat
        for seat in seats
        if seat.available
        and all(value is None or getattr(seat, name) == value for name, value in wanted.items())
    ]


def status_updated_at(seats: list[SeatState]) -> datetime | None:
    """사용 중인 좌석 현황 가운데 가장 오래된 갱신 시각. 읽은 현황이 하나도 없으면 None.

    사용 중지 좌석과 현황이 없는 좌석(unknown)은 따지지 않는다.
    """
    observed = [
        seat.observed_at
        for seat in seats
        if seat.status != "disabled" and seat.observed_at is not None
    ]
    return min(observed) if observed else None
