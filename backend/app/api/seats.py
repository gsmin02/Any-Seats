"""좌석 API: 배치도(GET /seats)와 조건 검색(GET /seats/available)."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.clock import SEOUL
from app.deps import get_now, get_pool
from app.services.seat_status import is_stale, stale_warning
from app.services.seats import SeatState, find_available, load_seats, status_updated_at

MAX_RECOMMENDATIONS = 3

router = APIRouter(tags=["좌석"])


class SeatView(BaseModel):
    seat_no: str
    zone: str
    row: int
    col: int
    window: bool
    outlet: bool
    partition: bool
    status: Literal["available", "occupied", "unknown", "disabled"]

    @classmethod
    def of(cls, seat: SeatState) -> "SeatView":
        return cls(
            seat_no=seat.seat_no,
            zone=seat.zone,
            row=seat.row,
            col=seat.col,
            window=seat.window,
            outlet=seat.outlet,
            partition=seat.partition,
            status=seat.status,
        )


class SeatSummary(BaseModel):
    total: int
    available: int
    available_window: int
    available_outlet: int
    available_partition: int


class SeatsResponse(BaseModel):
    server_now: datetime
    status_updated_at: datetime | None
    stale: bool
    summary: SeatSummary
    seats: list[SeatView]


class SeatConditions(BaseModel):
    window: bool | None
    outlet: bool | None
    partition: bool | None


class AvailableSeatsResponse(BaseModel):
    server_now: datetime
    status_updated_at: datetime | None
    stale: bool
    warning: str | None
    conditions: SeatConditions
    matched_count: int
    seats: list[SeatView]


def _local(value: datetime | None) -> datetime | None:
    return value.astimezone(SEOUL) if value else None


@router.get("/seats")
def get_seats(
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> SeatsResponse:
    with pool.connection() as conn:
        seats = load_seats(conn)
    updated_at = status_updated_at(seats)
    available = [seat for seat in seats if seat.available]
    return SeatsResponse(
        server_now=now,
        status_updated_at=_local(updated_at),
        stale=is_stale(updated_at, now),
        summary=SeatSummary(
            total=len(seats),
            available=len(available),
            available_window=sum(seat.window for seat in available),
            available_outlet=sum(seat.outlet for seat in available),
            available_partition=sum(seat.partition for seat in available),
        ),
        seats=[SeatView.of(seat) for seat in seats],
    )


@router.get("/seats/available")
def get_available_seats(
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
    window: bool | None = None,
    outlet: bool | None = None,
    partition: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_RECOMMENDATIONS)] = MAX_RECOMMENDATIONS,
) -> AvailableSeatsResponse:
    """조건(창가·콘센트·칸막이)에 맞는 빈자리를 좌석 번호 순으로 최대 3개 돌려준다.

    조건을 생략하면 따지지 않고, false면 그 속성이 없는 좌석만 고른다.
    """
    with pool.connection() as conn:
        seats = load_seats(conn)
    updated_at = status_updated_at(seats)
    matched = find_available(seats, window=window, outlet=outlet, partition=partition)
    return AvailableSeatsResponse(
        server_now=now,
        status_updated_at=_local(updated_at),
        stale=is_stale(updated_at, now),
        warning=stale_warning(updated_at, now),
        conditions=SeatConditions(window=window, outlet=outlet, partition=partition),
        matched_count=len(matched),
        seats=[SeatView.of(seat) for seat in matched[:limit]],
    )
