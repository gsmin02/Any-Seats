"""알림 API: 내 알림 목록과 읽음 처리. 앱은 10초마다 목록을 읽어 배지를 갱신한다(ADR 0009·0036)."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict

from app.deps import StudentNo, get_now, get_pool
from app.errors import NotFound
from app.services.notifications import (
    count_unread,
    list_notifications,
    mark_all_read,
    mark_read,
)
from app.services.usages import settle_member

router = APIRouter(tags=["알림"])


class NotificationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: Literal[
        "usage_started", "checkin_reminder", "end_reminder", "usage_extended", "usage_ended"
    ]
    title: str
    body: str
    reference_at: datetime | None
    created_at: datetime
    read_at: datetime | None
    valid: bool


class NotificationsResponse(BaseModel):
    server_now: datetime
    unread_count: int
    notifications: list[NotificationView]


class NotificationReadResponse(BaseModel):
    server_now: datetime
    notification: NotificationView
    unread_count: int


class ReadAllResponse(BaseModel):
    server_now: datetime
    updated: int
    unread_count: int


@router.get("/me/notifications")
def get_my_notifications(
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> NotificationsResponse:
    """최근 알림 50건(새 알림부터)과 배지 수(읽지 않았고 효력이 있는 알림 수)."""
    with pool.connection() as conn:
        member_id = settle_member(conn, student_no, now)
        if member_id is None:
            return NotificationsResponse(server_now=now, unread_count=0, notifications=[])
        items = list_notifications(conn, member_id, now)
        unread = count_unread(conn, member_id, now)
    return NotificationsResponse(
        server_now=now,
        unread_count=unread,
        notifications=[NotificationView.model_validate(item) for item in items],
    )


@router.patch("/me/notifications/{notification_id}/read")
def read_notification(
    notification_id: int,
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> NotificationReadResponse:
    """알림 하나를 읽음으로 표시한다. 다른 학생의 알림이면 404."""
    with pool.connection() as conn:
        member_id = settle_member(conn, student_no, now)
        if member_id is None:
            raise NotFound("NOTIFICATION_NOT_FOUND", "알림을 찾을 수 없습니다.")
        item = mark_read(conn, member_id, notification_id, now)
        unread = count_unread(conn, member_id, now)
    return NotificationReadResponse(
        server_now=now,
        notification=NotificationView.model_validate(item),
        unread_count=unread,
    )


@router.post("/me/notifications/read-all")
def read_all_notifications(
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> ReadAllResponse:
    """읽지 않은 알림을 모두 읽음으로 표시한다."""
    with pool.connection() as conn:
        member_id = settle_member(conn, student_no, now)
        if member_id is None:
            return ReadAllResponse(server_now=now, updated=0, unread_count=0)
        updated = mark_all_read(conn, member_id, now)
        unread = count_unread(conn, member_id, now)
    return ReadAllResponse(server_now=now, updated=updated, unread_count=unread)
