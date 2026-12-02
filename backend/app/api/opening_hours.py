"""GET /opening-hours: 지금 열려 있는지와 첫 폐관 시각."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.deps import get_now, get_pool
from app.domain.opening_hours import first_closing, next_opening
from app.domain.policy import load_policy
from app.services.calendar import load_exam_periods

router = APIRouter(tags=["운영 시간"])


class RegularHours(BaseModel):
    open: str
    close: str


class OpeningHoursResponse(BaseModel):
    server_now: datetime
    is_open: bool
    closes_at: datetime | None
    next_opens_at: datetime | None
    regular_hours: RegularHours


@router.get("/opening-hours")
def get_opening_hours(
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> OpeningHoursResponse:
    with pool.connection() as conn:
        policy = load_policy(conn)
        exams = load_exam_periods(conn, now)
    closes_at = first_closing(now, policy, exams)
    return OpeningHoursResponse(
        server_now=now,
        is_open=closes_at is not None,
        closes_at=closes_at,
        next_opens_at=None if closes_at else next_opening(now, policy, exams),
        regular_hours=RegularHours(
            open=policy.regular_open.strftime("%H:%M"),
            close=policy.regular_close.strftime("%H:%M"),
        ),
    )
