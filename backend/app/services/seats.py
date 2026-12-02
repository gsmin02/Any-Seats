"""좌석 속성과 마지막으로 읽은 현황."""

from dataclasses import dataclass
from datetime import datetime

import psycopg


@dataclass(frozen=True)
class SeatState:
    seat_no: str
    zone: str
    row: int
    col: int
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
        SELECT s.seat_no, s.zone, s.row_no, s.col_no, s.is_window, s.has_outlet,
               s.has_partition, s.enabled, st.occupied, st.observed_at
        FROM seats s
        LEFT JOIN seat_status st ON st.seat_id = s.id
        ORDER BY s.seat_no
        """
    ).fetchall()
    return [
        SeatState(
            seat_no=row["seat_no"],
            zone=row["zone"],
            row=row["row_no"],
            col=row["col_no"],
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
