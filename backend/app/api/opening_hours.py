"""GET /opening-hours: 지금 열려 있는지와 첫 폐관 시각."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.clock import SEOUL
from app.deps import get_now, get_pool
from app.domain.opening_hours import first_closing, next_opening
from app.domain.policy import load_policy
from app.services.calendar import load_exam_periods

router = APIRouter(tags=["운영 시간"])


class RegularHours(BaseModel):
    open: str
    close: str


class ExamPeriodRange(BaseModel):
    starts_at: datetime
    ends_at: datetime


class OpeningHoursResponse(BaseModel):
    server_now: datetime
    is_open: bool
    closes_at: datetime | None
    next_opens_at: datetime | None
    regular_hours: RegularHours
    # 운영 모드: 지금이 관리자가 등록한 시험기간 안이면 exam, 아니면 regular(평시)
    mode: Literal["regular", "exam"] = "regular"
    # 지금 진행 중이거나 앞으로 올 시험기간(시작 순)
    exam_periods: list[ExamPeriodRange] = []


@router.get("/opening-hours")
def get_opening_hours(
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> OpeningHoursResponse:
    with pool.connection() as conn:
        policy = load_policy(conn)
        exams = load_exam_periods(conn, now)
    closes_at = first_closing(now, policy, exams)
    ahead = [period for period in exams if period.end > now]
    in_exam = any(period.start <= now for period in ahead)
    return OpeningHoursResponse(
        server_now=now,
        is_open=closes_at is not None,
        closes_at=closes_at,
        next_opens_at=None if closes_at else next_opening(now, policy, exams),
        regular_hours=RegularHours(
            open=policy.regular_open.strftime("%H:%M"),
            close=policy.regular_close.strftime("%H:%M"),
        ),
        mode="exam" if in_exam else "regular",
        exam_periods=[
            ExamPeriodRange(
                starts_at=period.start.astimezone(SEOUL), ends_at=period.end.astimezone(SEOUL)
            )
            for period in ahead
        ],
    )
