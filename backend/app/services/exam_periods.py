"""관리자가 등록하는 시험기간(ADR 0004·0031).

기간은 [시작, 종료)이고 서로 겹칠 수 없다. 겹침은 EXCLUDE 제약이 마지막으로 막는다.
"""

from dataclasses import dataclass
from datetime import date, datetime

import psycopg
from psycopg import errors

from app.clock import SEOUL
from app.domain.policy import Policy
from app.errors import NotFound, RuleViolation

_SELECT = "SELECT id, starts_at, ends_at, note, created_at FROM exam_periods "


@dataclass(frozen=True)
class ExamPeriod:
    id: int
    starts_at: datetime
    ends_at: datetime
    note: str | None
    created_at: datetime


def date_range(start: date, end: date, policy: Policy) -> tuple[datetime, datetime]:
    """날짜만 받은 기간: 첫날 평소 개관 시각부터 마지막 날 평소 폐관 시각까지 연속 개방."""
    return (
        datetime.combine(start, policy.regular_open, tzinfo=SEOUL),
        datetime.combine(end, policy.regular_close, tzinfo=SEOUL),
    )


def list_periods(conn: psycopg.Connection) -> list[ExamPeriod]:
    rows = conn.execute(_SELECT + "ORDER BY starts_at").fetchall()
    return [ExamPeriod(**row) for row in rows]


def _overlap_error(
    conn: psycopg.Connection, starts_at: datetime, ends_at: datetime
) -> RuleViolation:
    row = conn.execute(
        _SELECT + "WHERE tstzrange(starts_at, ends_at, '[)') && tstzrange(%s, %s, '[)') LIMIT 1",
        (starts_at, ends_at),
    ).fetchone()
    other = ExamPeriod(**row) if row else None
    detail = f"({_span(other)})" if other else ""
    return RuleViolation(
        "EXAM_PERIOD_OVERLAP",
        f"이미 등록된 시험기간{detail}과 겹칩니다. 기존 기간을 지우거나 겹치지 않게 입력해 주세요.",
        conflicting_id=other.id if other else None,
    )


def _span(period: ExamPeriod) -> str:
    start = period.starts_at.astimezone(SEOUL)
    end = period.ends_at.astimezone(SEOUL)
    return f"{start.month}월 {start.day}일 {start:%H:%M}~{end.month}월 {end.day}일 {end:%H:%M}"


def create_period(
    conn: psycopg.Connection,
    starts_at: datetime,
    ends_at: datetime,
    note: str | None,
    now: datetime,
) -> ExamPeriod:
    try:
        with conn.transaction():
            row = conn.execute(
                """
                INSERT INTO exam_periods (starts_at, ends_at, note, created_at)
                VALUES (%s, %s, %s, %s)
                RETURNING id, starts_at, ends_at, note, created_at
                """,
                (starts_at, ends_at, note, now),
            ).fetchone()
    except errors.ExclusionViolation:
        raise _overlap_error(conn, starts_at, ends_at) from None
    return ExamPeriod(**row)


def delete_period(conn: psycopg.Connection, period_id: int) -> ExamPeriod:
    row = conn.execute(
        "DELETE FROM exam_periods WHERE id = %s RETURNING id, starts_at, ends_at, note, created_at",
        (period_id,),
    ).fetchone()
    if row is None:
        raise NotFound("EXAM_PERIOD_NOT_FOUND", "시험기간을 찾을 수 없습니다.")
    return ExamPeriod(**row)
