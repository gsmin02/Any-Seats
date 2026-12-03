"""시간형 알림(ADR 0025): 등록 10분 뒤 입실 확인 알림과 종료 30분 전 예고.

예고마다 가리키는 시각을 reference_at으로 남긴다. 연장으로 종료 시각이 바뀌면 새 예고를 만든다.
"""

from collections.abc import Sequence
from datetime import datetime

import psycopg

from app.clock import hm
from app.domain.opening_hours import Interval
from app.domain.policy import Policy, load_policy
from app.domain.usage_rules import plan_extension
from app.errors import RuleViolation
from app.services.calendar import load_exam_periods
from app.services.notifications import add_notification


def send_checkin_reminders(conn: psycopg.Connection, now: datetime) -> int:
    """등록 10분 뒤 입실 확인 알림. 입실 확인 마감이 지났으면 보내지 않는다."""
    policy = load_policy(conn)
    rows = conn.execute(
        """
        SELECT u.id, u.member_id, s.seat_no, u.checkin_deadline
        FROM usages u JOIN seats s ON s.id = u.seat_id
        WHERE u.status = 'ACTIVE'
          AND u.started_at + %(after)s <= %(now)s AND %(now)s < u.checkin_deadline
          AND NOT EXISTS (
              SELECT 1 FROM notifications n
              WHERE n.event_key = 'usage:' || u.id || ':checkin_reminder'
          )
        """,
        {"after": policy.checkin_reminder_after, "now": now},
    ).fetchall()
    sent = 0
    for row in rows:
        deadline = row["checkin_deadline"]
        sent += add_notification(
            conn,
            member_id=row["member_id"],
            usage_id=row["id"],
            kind="checkin_reminder",
            title="학교 앱에서 입실 확인을 해 주세요",
            body=(
                f"{row['seat_no']} 좌석은 {hm(deadline)}까지 학교 좌석 앱에서 입실 확인을 해야 "
                "합니다. 학교 앱에서 자리가 해제됐다면 자리있니에서 '반납 완료'를 눌러 주세요."
            ),
            event_key=f"usage:{row['id']}:checkin_reminder",
            now=now,
            reference_at=deadline,
        )
    return sent


def send_end_reminders(conn: psycopg.Connection, now: datetime) -> int:
    """종료 30분 전 예고. 연장 회차마다 한 번씩, 지금 종료 시각을 가리켜 만든다."""
    policy = load_policy(conn)
    rows = conn.execute(
        """
        SELECT u.id, u.member_id, s.seat_no, u.ends_at, u.extension_count
        FROM usages u JOIN seats s ON s.id = u.seat_id
        WHERE u.status = 'ACTIVE'
          AND u.ends_at - %(before)s <= %(now)s AND %(now)s < u.ends_at
          AND NOT EXISTS (
              SELECT 1 FROM notifications n
              WHERE n.event_key = 'usage:' || u.id || ':end_reminder:' || u.extension_count
          )
        """,
        {"before": policy.end_reminder_before, "now": now},
    ).fetchall()
    if not rows:
        return 0
    exams = load_exam_periods(conn, now)
    sent = 0
    for row in rows:
        advice = _extension_advice(row["ends_at"], row["extension_count"], now, policy, exams)
        sent += add_notification(
            conn,
            member_id=row["member_id"],
            usage_id=row["id"],
            kind="end_reminder",
            title=f"{hm(row['ends_at'])}에 이용이 끝납니다",
            body=f"{row['seat_no']} 좌석 이용이 {hm(row['ends_at'])}에 끝납니다. {advice}",
            event_key=f"usage:{row['id']}:end_reminder:{row['extension_count']}",
            now=now,
            reference_at=row["ends_at"],
        )
    return sent


def _extension_advice(
    ends_at: datetime,
    extension_count: int,
    now: datetime,
    policy: Policy,
    exams: Sequence[Interval],
) -> str:
    """지금 연장할 수 있는지에 맞춘 안내. 연장 판정은 '연장 완료'와 같은 규칙을 쓴다."""
    try:
        plan_extension(
            status="ACTIVE",
            ends_at=ends_at,
            extension_count=extension_count,
            now=now,
            policy=policy,
            exams=exams,
        )
    except RuleViolation as exc:
        if exc.code == "TOO_EARLY":
            return exc.message
        return f"{exc.message} 퇴실할 때 학교 좌석 앱에서 반납하고 '반납 완료'를 눌러 주세요."
    return "더 이용하려면 학교 좌석 앱에서 연장한 뒤 '연장 완료'를 눌러 주세요."
