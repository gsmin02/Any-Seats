"""이용 기록 저장과 만료 정리(ADR 0006·0008).

종료 시각이 지난 활성 기록은 정리 작업(tick)을 기다리지 않고 조회·판정 때도 끝낸다.
"""

from dataclasses import dataclass
from datetime import datetime

import psycopg
from psycopg import errors

from app.clock import hm
from app.domain.opening_hours import first_closing
from app.domain.policy import load_policy
from app.domain.usage_rules import UsagePlan, plan_extension, plan_usage
from app.errors import NotFound, RuleViolation
from app.services.calendar import load_exam_periods
from app.services.notifications import add_notification
from app.services.seats import find_available, load_seats

_USAGE_SELECT = """
    SELECT u.id, u.member_id, s.seat_no, u.status, u.started_at, u.ends_at,
           u.checkin_deadline, u.extension_count, u.ended_at, u.end_reason
    FROM usages u JOIN seats s ON s.id = u.seat_id
"""

_ENDED_MESSAGES = {
    "RETURNED": (
        "반납 완료를 기록했습니다",
        "{seat_no} 좌석 이용 기록을 {end}에 끝냈습니다.",
    ),
    "EXPIRED": (
        "이용 시간이 끝났습니다",
        "{seat_no} 좌석 이용 시간이 {end}에 끝났습니다. 학교 앱에서도 퇴실을 확인해 주세요.",
    ),
    "CLOSED": (
        "폐관으로 이용이 끝났습니다",
        "폐관 시각 {end}에 {seat_no} 좌석 이용 기록을 끝냈습니다.",
    ),
}


@dataclass(frozen=True)
class Usage:
    id: int
    member_id: int
    seat_no: str
    status: str
    started_at: datetime
    ends_at: datetime
    checkin_deadline: datetime
    extension_count: int
    ended_at: datetime | None
    end_reason: str | None


def settle_member(conn: psycopg.Connection, student_no: str, now: datetime) -> int | None:
    """학번의 회원을 찾아 종료 시각이 지난 기록을 끝낸다.

    따로 확정하므로 뒤이은 요청이 거절돼도 만료 정리는 남는다. 회원이 없으면 None.
    """
    with conn.transaction():
        row = conn.execute("SELECT id FROM members WHERE student_no = %s", (student_no,)).fetchone()
        if row is None:
            return None
        end_due_usages(conn, now, member_id=row["id"])
    return row["id"]


def get_usage(conn: psycopg.Connection, usage_id: int) -> Usage | None:
    row = conn.execute(_USAGE_SELECT + "WHERE u.id = %s", (usage_id,)).fetchone()
    return Usage(**row) if row else None


def my_active_usage(conn: psycopg.Connection, student_no: str, now: datetime) -> Usage | None:
    """학생의 활성 이용. 종료 시각이 지난 기록은 먼저 끝내므로 돌려주지 않는다."""
    member_id = settle_member(conn, student_no, now)
    if member_id is None:
        return None
    row = conn.execute(
        _USAGE_SELECT + "WHERE u.member_id = %s AND u.status = 'ACTIVE'", (member_id,)
    ).fetchone()
    return Usage(**row) if row else None


def _started_body(seat_no: str, plan: UsagePlan) -> str:
    shortened = " 폐관 시각에 맞춰 이용 시간이 짧아졌습니다." if plan.shortened else ""
    return (
        f"{seat_no} 좌석을 {hm(plan.ends_at)}까지 이용합니다.{shortened} "
        f"학교 앱에서 {hm(plan.checkin_deadline)}까지 입실 확인을 해 주세요."
    )


def start_usage(
    conn: psycopg.Connection, student_no: str, name: str, seat_no: str, now: datetime
) -> tuple[Usage, bool]:
    """'배정 완료' 기록. 회원별·좌석별 활성 기록 1건은 부분 UNIQUE 인덱스가 마지막으로 막는다.

    회원 생성과 이름 변경은 기록과 같은 트랜잭션에 두어, 거절된 요청은 회원을 남기지 않는다.
    첫 폐관 때문에 1회 이용 시간보다 짧아졌는지를 함께 돌려준다.
    """
    with conn.transaction():
        # 본인뿐 아니라 다른 학생의 기록도 종료 시각이 지났으면 먼저 끝내 좌석을 비운다.
        end_due_usages(conn, now)
    seat = conn.execute(
        "SELECT id, enabled, is_window, has_outlet, has_partition FROM seats WHERE seat_no = %s",
        (seat_no,),
    ).fetchone()
    if seat is None:
        raise NotFound("SEAT_NOT_FOUND", f"{seat_no} 좌석을 찾을 수 없습니다.")
    if not seat["enabled"]:
        raise RuleViolation("SEAT_DISABLED", f"{seat_no} 좌석은 사용 중지 상태입니다.")
    plan = plan_usage(now, load_policy(conn), load_exam_periods(conn, now, lock=True))
    # 이름은 마지막 입력으로 바꾼다.
    member_id = conn.execute(
        """
        INSERT INTO members (student_no, name, created_at) VALUES (%s, %s, %s)
        ON CONFLICT (student_no) DO UPDATE SET name = EXCLUDED.name
        RETURNING id
        """,
        (student_no, name, now),
    ).fetchone()["id"]
    try:
        with conn.transaction():
            usage_id = _insert_usage(conn, member_id, seat["id"], plan, now)
    except errors.UniqueViolation as exc:
        if exc.diag.constraint_name not in (
            "usages_one_active_per_member",
            "usages_one_active_per_seat",
        ):
            raise
        # 두 제약이 함께 걸릴 수 있다(같은 학생이 같은 좌석을 다시 기록). 본인 기록을 먼저 알린다.
        if active := _active_usage_error(conn, member_id):
            raise active from None
        if exc.diag.constraint_name == "usages_one_active_per_seat":
            raise _seat_taken_error(conn, seat_no, seat) from None
        # 회원 제약에 걸렸지만 그 사이 기존 기록이 끝났다. 다시 누르면 기록된다.
        raise RuleViolation(
            "USAGE_CHANGED",
            "방금 끝난 이용 기록과 겹쳤습니다. '배정 완료'를 다시 눌러 주세요.",
        ) from None
    add_notification(
        conn,
        member_id=member_id,
        usage_id=usage_id,
        kind="usage_started",
        title="배정 완료를 기록했습니다",
        body=_started_body(seat_no, plan),
        event_key=f"usage:{usage_id}:started",
        now=now,
    )
    return get_usage(conn, usage_id), plan.shortened


def _insert_usage(
    conn: psycopg.Connection, member_id: int, seat_id: int, plan: UsagePlan, now: datetime
) -> int:
    return conn.execute(
        """
        INSERT INTO usages
            (member_id, seat_id, started_at, ends_at, checkin_deadline, created_at, updated_at)
        VALUES (%(member_id)s, %(seat_id)s, %(now)s, %(ends_at)s, %(deadline)s, %(now)s, %(now)s)
        RETURNING id
        """,
        {
            "member_id": member_id,
            "seat_id": seat_id,
            "now": now,
            "ends_at": plan.ends_at,
            "deadline": plan.checkin_deadline,
        },
    ).fetchone()["id"]


def _active_usage_error(conn: psycopg.Connection, member_id: int) -> RuleViolation | None:
    """기존 기록과 다시 등록할 수 있는 방법을 함께 알려 준다(발표 v4 17장). 없으면 None."""
    current = conn.execute(
        _USAGE_SELECT + "WHERE u.member_id = %s AND u.status = 'ACTIVE'", (member_id,)
    ).fetchone()
    if current is None:
        return None
    return RuleViolation(
        "ACTIVE_USAGE_EXISTS",
        f"이미 {current['seat_no']}석 이용 기록이 있습니다(종료 {hm(current['ends_at'])}). "
        "학교 앱에서 반납한 뒤 '반납 완료'를 누르고 다시 등록해 주세요.",
        usage={
            "id": current["id"],
            "seat_no": current["seat_no"],
            "ends_at": current["ends_at"],
        },
    )


def _seat_taken_error(conn: psycopg.Connection, seat_no: str, seat: dict) -> RuleViolation:
    """다른 학생이 이미 '배정 완료'한 좌석. 같은 속성의 다른 빈자리를 함께 추천한다."""
    # 현황(센서)에는 아직 빈자리로 보여도 다른 학생이 기록한 좌석은 추천하지 않는다.
    recorded = {
        row["seat_no"]
        for row in conn.execute(
            "SELECT s.seat_no FROM usages u JOIN seats s ON s.id = u.seat_id"
            " WHERE u.status = 'ACTIVE'"
        )
    }
    seats = [s for s in load_seats(conn) if s.seat_no not in recorded]
    wanted = {
        "window": seat["is_window"] or None,
        "outlet": seat["has_outlet"] or None,
        "partition": seat["has_partition"] or None,
    }
    others = [s for s in find_available(seats, **wanted) if s.seat_no != seat_no]
    if not others:
        others = [s for s in seats if s.available and s.seat_no != seat_no]
    return RuleViolation(
        "SEAT_ALREADY_ASSIGNED",
        f"{seat_no}석은 다른 이용자가 이미 배정 완료를 기록했습니다. "
        "학교 앱에서 배정된 좌석 번호를 확인하거나 다른 빈자리를 골라 주세요.",
        alternatives=[s.seat_no for s in others[:3]],
    )


def _lock_own_usage(
    conn: psycopg.Connection, student_no: str, usage_id: int, now: datetime
) -> Usage:
    """종료 시각이 지난 기록을 먼저 끝낸 뒤 학생 본인의 이용 기록을 잠그고 읽는다."""
    settle_member(conn, student_no, now)
    row = conn.execute(
        _USAGE_SELECT
        + """
        JOIN members m ON m.id = u.member_id
        WHERE u.id = %s AND m.student_no = %s
        FOR UPDATE OF u
        """,
        (usage_id, student_no),
    ).fetchone()
    if row is None:
        raise NotFound("USAGE_NOT_FOUND", "이용 기록을 찾을 수 없습니다.")
    return Usage(**row)


def extend_usage(conn: psycopg.Connection, student_no: str, usage_id: int, now: datetime) -> Usage:
    """'연장 완료' 기록. 인정 조건과 거절 사유의 순서는 plan_extension이 정한다."""
    usage = _lock_own_usage(conn, student_no, usage_id, now)
    policy = load_policy(conn)
    new_end = plan_extension(
        status=usage.status,
        ends_at=usage.ends_at,
        extension_count=usage.extension_count,
        now=now,
        policy=policy,
        exams=load_exam_periods(conn, now, lock=True),
    )
    count = usage.extension_count + 1
    conn.execute(
        "UPDATE usages SET ends_at = %s, extension_count = %s, updated_at = %s WHERE id = %s",
        (new_end, count, now, usage.id),
    )
    add_notification(
        conn,
        member_id=usage.member_id,
        usage_id=usage.id,
        kind="usage_extended",
        title="연장 완료를 기록했습니다",
        body=(
            f"{usage.seat_no} 좌석 이용이 {hm(new_end)}까지 늘었습니다"
            f"(연장 {count}/{policy.max_extensions}회)."
        ),
        event_key=f"usage:{usage.id}:extended:{count}",
        now=now,
    )
    return get_usage(conn, usage.id)


def end_due_usages(conn: psycopg.Connection, now: datetime, *, member_id: int | None = None) -> int:
    """종료 시각이 지난 활성 기록을 그 종료 시각으로 끝내고, 끝낸 건수를 돌려준다.

    종료 시각에 도서관이 닫혀 있으면 폐관 종료(CLOSED), 아니면 만료(EXPIRED)다.
    member_id를 주면 그 회원의 기록만 본다.
    """
    due = conn.execute(
        """
        SELECT id, ends_at FROM usages
        WHERE status = 'ACTIVE' AND ends_at <= %(now)s
          AND (%(member_id)s::bigint IS NULL OR member_id = %(member_id)s)
        ORDER BY id
        FOR UPDATE
        """,
        {"now": now, "member_id": member_id},
    ).fetchall()
    if not due:
        return 0
    policy = load_policy(conn)
    exams = load_exam_periods(conn, min(row["ends_at"] for row in due))
    reasons = [
        "CLOSED" if first_closing(row["ends_at"], policy, exams) is None else "EXPIRED"
        for row in due
    ]
    # 그 사이 다른 요청이 끝냈거나 종료 시각을 바꾼 기록은 건드리지 않는다.
    ended = conn.execute(
        """
        UPDATE usages u
        SET status = 'ENDED', ended_at = u.ends_at, end_reason = x.reason, updated_at = %(now)s
        FROM unnest(%(ids)s::bigint[], %(ends)s::timestamptz[], %(reasons)s::text[])
                 AS x (id, ends_at, reason),
             seats s
        WHERE u.id = x.id AND u.status = 'ACTIVE' AND u.ends_at = x.ends_at
          AND s.id = u.seat_id
        RETURNING u.id, u.member_id, u.ends_at, u.end_reason, s.seat_no
        """,
        {
            "now": now,
            "ids": [row["id"] for row in due],
            "ends": [row["ends_at"] for row in due],
            "reasons": reasons,
        },
    ).fetchall()
    for row in ended:
        _notify_ended(
            conn,
            member_id=row["member_id"],
            usage_id=row["id"],
            seat_no=row["seat_no"],
            reason=row["end_reason"],
            ended_at=row["ends_at"],
            now=now,
        )
    return len(ended)


def return_usage(conn: psycopg.Connection, student_no: str, usage_id: int, now: datetime) -> Usage:
    """'반납 완료' 기록. 누른 시각에 끝낸다."""
    usage = _lock_own_usage(conn, student_no, usage_id, now)
    if usage.status != "ACTIVE":
        raise RuleViolation("NOT_ACTIVE", "이미 끝난 이용 기록입니다.")
    conn.execute(
        """
        UPDATE usages
        SET status = 'ENDED', ended_at = %(now)s, end_reason = 'RETURNED', updated_at = %(now)s
        WHERE id = %(id)s
        """,
        {"now": now, "id": usage.id},
    )
    _notify_ended(
        conn,
        member_id=usage.member_id,
        usage_id=usage.id,
        seat_no=usage.seat_no,
        reason="RETURNED",
        ended_at=now,
        now=now,
    )
    return get_usage(conn, usage.id)


def _notify_ended(
    conn: psycopg.Connection,
    *,
    member_id: int,
    usage_id: int,
    seat_no: str,
    reason: str,
    ended_at: datetime,
    now: datetime,
) -> None:
    title, body = _ENDED_MESSAGES[reason]
    add_notification(
        conn,
        member_id=member_id,
        usage_id=usage_id,
        kind="usage_ended",
        title=title,
        body=body.format(seat_no=seat_no, end=hm(ended_at)),
        event_key=f"usage:{usage_id}:ended",
        now=now,
    )
