"""관리자가 등록하는 시험기간(ADR 0004·0031).

기간은 [시작, 종료)이고 서로 겹칠 수 없다. 겹침은 EXCLUDE 제약이 마지막으로 막는다.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import psycopg
from psycopg import errors

from app.clock import SEOUL, hm
from app.domain.opening_hours import Interval, first_closing
from app.domain.policy import Policy, load_policy
from app.errors import NotFound, RuleViolation
from app.services.usages import end_due_usages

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
    conn: psycopg.Connection, starts_at: datetime, ends_at: datetime, exclude_id: int = 0
) -> RuleViolation:
    row = conn.execute(
        _SELECT
        + "WHERE tstzrange(starts_at, ends_at, '[)') && tstzrange(%s, %s, '[)') AND id <> %s"
        + " LIMIT 1",
        (starts_at, ends_at, exclude_id),
    ).fetchone()
    other = ExamPeriod(**row) if row else None
    detail = f"({_span(other)})" if other else ""
    return RuleViolation(
        "EXAM_PERIOD_OVERLAP",
        f"이미 등록된 시험기간{detail}과 겹칩니다. 기존 기간을 지우거나 겹치지 않게 입력해 주세요.",
        conflicting_id=other.id if other else None,
    )


def _day_time(value: datetime) -> str:
    local = value.astimezone(SEOUL)
    return f"{local.month}월 {local.day}일 {hm(local)}"


def _span(period: ExamPeriod) -> str:
    return f"{_day_time(period.starts_at)}~{_day_time(period.ends_at)}"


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


def _lock_period(conn: psycopg.Connection, period_id: int, now: datetime) -> ExamPeriod:
    """종료 시각이 지난 기록을 먼저 끝내 확정한 뒤 기간 행을 잠근다.

    이용 기록을 고치는 일을 기간 잠금 전에 마쳐야 '연장 완료'(이용 기록 → 기간 순으로 잠금)와
    잠금 순서가 엇갈리지 않는다.
    """
    with conn.transaction():
        end_due_usages(conn, now)
    row = conn.execute(_SELECT + "WHERE id = %s FOR UPDATE", (period_id,)).fetchone()
    if row is None:
        raise NotFound("EXAM_PERIOD_NOT_FOUND", "시험기간을 찾을 수 없습니다.")
    return ExamPeriod(**row)


def _reject_conflicts(
    conn: psycopg.Connection, period_id: int, replacement: Interval | None, now: datetime
) -> None:
    """기간을 바꾸거나 지운 일정에서 활성 이용의 종료 시각이 첫 폐관을 넘으면 거절한다."""
    rows = conn.execute(
        "SELECT starts_at, ends_at FROM exam_periods WHERE id <> %s AND ends_at > %s",
        (period_id, now - timedelta(days=1)),
    ).fetchall()
    exams = [Interval(row["starts_at"], row["ends_at"]) for row in rows]
    if replacement:
        exams.append(replacement)
    closing = first_closing(now, load_policy(conn), exams)
    late = [
        row["ends_at"]
        for row in conn.execute(
            "SELECT ends_at FROM usages WHERE status = 'ACTIVE' AND ends_at > %s", (now,)
        )
        if closing is None or row["ends_at"] > closing
    ]
    if late:
        latest = max(late)
        closes = f"바뀐 폐관 시각({_day_time(closing)})" if closing else "바뀐 일정의 지금 시각"
        raise RuleViolation(
            "EXAM_PERIOD_IN_USE",
            f"이용 중인 기록 {len(late)}건의 종료 시각이 {closes}보다 늦어 바꿀 수 없습니다. "
            f"{_day_time(latest)} 이후에 다시 시도해 주세요.",
            conflicts=len(late),
            available_from=latest,
        )


def replace_period(
    conn: psycopg.Connection,
    period_id: int,
    starts_at: datetime,
    ends_at: datetime,
    note: str | None,
    now: datetime,
) -> ExamPeriod:
    """기간 범위를 바꾼다. 줄여서 활성 이용과 충돌하면 거절한다(ADR 0031)."""
    _lock_period(conn, period_id, now)
    _reject_conflicts(conn, period_id, Interval(starts_at, ends_at), now)
    try:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE exam_periods SET starts_at = %s, ends_at = %s, note = %s WHERE id = %s
                RETURNING id, starts_at, ends_at, note, created_at
                """,
                (starts_at, ends_at, note, period_id),
            ).fetchone()
    except errors.ExclusionViolation:
        raise _overlap_error(conn, starts_at, ends_at, exclude_id=period_id) from None
    return ExamPeriod(**row)


def delete_period(conn: psycopg.Connection, period_id: int, now: datetime) -> ExamPeriod:
    """기간을 지운다. 이 기간에 기대어 남은 활성 이용이 있으면 거절한다(ADR 0031)."""
    period = _lock_period(conn, period_id, now)
    _reject_conflicts(conn, period_id, None, now)
    conn.execute("DELETE FROM exam_periods WHERE id = %s", (period_id,))
    return period
