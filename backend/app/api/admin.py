"""관리자 API(ADR 0014·0031): 시험기간 등록·조회·수정·삭제. ADMIN_TOKEN 헤더로만 막는다."""

import hmac
from datetime import date, datetime
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, Header, Request
from psycopg_pool import ConnectionPool
from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, model_validator

from app.deps import get_now, get_pool
from app.domain.policy import load_policy
from app.errors import Forbidden, Unauthorized
from app.services.exam_periods import (
    create_period,
    date_range,
    delete_period,
    list_periods,
    replace_period,
)


def require_admin(
    request: Request,
    token: Annotated[str | None, Header(alias="X-Admin-Token")] = None,
) -> None:
    expected = request.app.state.settings.admin_token
    if not expected:
        raise Forbidden(
            "ADMIN_DISABLED", "ADMIN_TOKEN이 설정되지 않아 관리자 기능을 쓸 수 없습니다."
        )
    if token is None or not hmac.compare_digest(token.encode(), expected.encode()):
        raise Unauthorized("ADMIN_TOKEN_INVALID", "관리자 토큰이 올바르지 않습니다.")


router = APIRouter(prefix="/admin", tags=["관리"], dependencies=[Depends(require_admin)])


class ExamPeriodInput(BaseModel):
    """날짜(start_date·end_date) 또는 시각(starts_at·ends_at) 한 쌍만 준다.

    날짜만 주면 첫날 07:00부터 마지막 날 22:00까지 연속 개방으로 등록한다(ADR 0004).
    """

    start_date: date | None = None
    end_date: date | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None

    @model_validator(mode="after")
    def _one_pair(self) -> "ExamPeriodInput":
        dates = (self.start_date, self.end_date)
        times = (self.starts_at, self.ends_at)
        if all(dates) and not any(times):
            if self.end_date < self.start_date:
                raise ValueError("마지막 날은 첫날과 같거나 뒤여야 합니다.")
        elif all(times) and not any(dates):
            if self.ends_at <= self.starts_at:
                raise ValueError("종료 시각은 시작 시각보다 뒤여야 합니다.")
        else:
            raise ValueError("start_date·end_date 또는 starts_at·ends_at 한 쌍만 주세요.")
        return self


class ExamPeriodView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    starts_at: datetime
    ends_at: datetime
    note: str | None
    created_at: datetime


class ExamPeriodResponse(BaseModel):
    server_now: datetime
    exam_period: ExamPeriodView


class ExamPeriodsResponse(BaseModel):
    server_now: datetime
    exam_periods: list[ExamPeriodView]


def _range(conn: psycopg.Connection, body: ExamPeriodInput) -> tuple[datetime, datetime]:
    if body.start_date:
        return date_range(body.start_date, body.end_date, load_policy(conn))
    return body.starts_at, body.ends_at


@router.post("/exam-periods", status_code=201)
def register_exam_period(
    body: ExamPeriodInput,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> ExamPeriodResponse:
    """시험기간을 등록한다. 이미 있는 기간과 겹치면 409."""
    with pool.connection() as conn:
        starts_at, ends_at = _range(conn, body)
        period = create_period(conn, starts_at, ends_at, body.note or None, now)
    return ExamPeriodResponse(server_now=now, exam_period=ExamPeriodView.model_validate(period))


@router.get("/exam-periods")
def get_exam_periods(
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> ExamPeriodsResponse:
    """등록된 시험기간 전체(시작 순)."""
    with pool.connection() as conn:
        periods = list_periods(conn)
    return ExamPeriodsResponse(
        server_now=now, exam_periods=[ExamPeriodView.model_validate(p) for p in periods]
    )


@router.put("/exam-periods/{period_id}")
def update_exam_period(
    period_id: int,
    body: ExamPeriodInput,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> ExamPeriodResponse:
    """기간 범위를 바꾼다. 줄여서 이용 중인 기록의 종료 시각이 폐관 뒤가 되면 409."""
    with pool.connection() as conn:
        starts_at, ends_at = _range(conn, body)
        period = replace_period(conn, period_id, starts_at, ends_at, body.note or None, now)
    return ExamPeriodResponse(server_now=now, exam_period=ExamPeriodView.model_validate(period))


@router.delete("/exam-periods/{period_id}")
def remove_exam_period(
    period_id: int,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> ExamPeriodResponse:
    """시험기간을 지우고 지운 기간을 돌려준다. 이 기간에 기대어 이용 중인 기록이 있으면 409."""
    with pool.connection() as conn:
        period = delete_period(conn, period_id, now)
    return ExamPeriodResponse(server_now=now, exam_period=ExamPeriodView.model_validate(period))
