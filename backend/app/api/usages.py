"""이용 기록 API: '배정 완료'·'연장 완료'와 내 활성 이용(GET /me/usage)."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.deps import STUDENT_NO_PATTERN, StudentNo, get_now, get_pool
from app.services.usages import (
    active_usage,
    end_due_usages,
    extend_usage,
    find_member_id,
    start_usage,
    upsert_member,
)

router = APIRouter(tags=["이용 기록"])


class UsageCreate(BaseModel):
    student_no: Annotated[str, Field(pattern=STUDENT_NO_PATTERN)]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    seat_no: str


class UsageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seat_no: str
    status: Literal["ACTIVE", "ENDED"]
    started_at: datetime
    ends_at: datetime
    checkin_deadline: datetime
    extension_count: int
    ended_at: datetime | None
    end_reason: Literal["RETURNED", "EXPIRED", "CLOSED"] | None


class UsageResponse(BaseModel):
    server_now: datetime
    usage: UsageView


class MyUsageResponse(BaseModel):
    server_now: datetime
    usage: UsageView | None


@router.post("/usages", status_code=201)
def register_usage(
    body: UsageCreate,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> UsageResponse:
    """'배정 완료': 학교 앱에서 배정받은 좌석을 기록한다. 활성 기록이 있으면 409."""
    with pool.connection() as conn:
        member_id = upsert_member(conn, body.student_no, body.name, now)
        end_due_usages(conn, now, member_id=member_id)
        usage = start_usage(conn, member_id, body.seat_no, now)
    return UsageResponse(server_now=now, usage=UsageView.model_validate(usage))


@router.post("/usages/{usage_id}/extend")
def extend(
    usage_id: int,
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> UsageResponse:
    """'연장 완료': 학교 앱에서 연장한 뒤 누른다. 조건을 못 채우면 409와 사유."""
    with pool.connection() as conn:
        usage = extend_usage(conn, student_no, usage_id, now)
    return UsageResponse(server_now=now, usage=UsageView.model_validate(usage))


@router.get("/me/usage")
def get_my_usage(
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> MyUsageResponse:
    """내 활성 이용. 없으면 usage가 null이다."""
    usage = None
    with pool.connection() as conn:
        member_id = find_member_id(conn, student_no)
        if member_id is not None:
            end_due_usages(conn, now, member_id=member_id)
            usage = active_usage(conn, member_id)
    view = UsageView.model_validate(usage) if usage else None
    return MyUsageResponse(server_now=now, usage=view)
