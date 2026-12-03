"""앱 안 알림 기록과 조회(ADR 0009·0025).

event_key가 같은 알림은 한 번만 생긴다. 같은 일을 여러 번 처리해도 알림이 늘지 않는다.
"""

from dataclasses import dataclass
from datetime import datetime

import psycopg

from app.errors import NotFound

RECENT_LIMIT = 50

# 예고(reference_at이 있는 알림)는 이용이 아직 활성이고, 가리키는 시각이 지나지 않았고,
# 그 시각이 지금 이용 기록의 값과 같을 때만 효력이 있다(ADR 0025). 나머지 알림은 늘 유효하다.
_VALID = """
    COALESCE(n.reference_at IS NULL OR (
        u.status = 'ACTIVE' AND %(now)s < n.reference_at
        AND n.reference_at = CASE n.kind
            WHEN 'end_reminder' THEN u.ends_at
            WHEN 'checkin_reminder' THEN u.checkin_deadline
        END
    ), false)
"""

_FROM = " FROM notifications n LEFT JOIN usages u ON u.id = n.usage_id "

_SELECT = f"""
    SELECT n.id, n.kind, n.title, n.body, n.reference_at, n.created_at, n.read_at,
           {_VALID} AS valid
    {_FROM}
"""


@dataclass(frozen=True)
class Notification:
    id: int
    kind: str
    title: str
    body: str
    reference_at: datetime | None
    created_at: datetime
    read_at: datetime | None
    valid: bool  # 효력. 효력을 잃은 예고는 배지에서 빼고 알림함에만 남긴다.


def add_notification(
    conn: psycopg.Connection,
    *,
    member_id: int,
    usage_id: int,
    kind: str,
    title: str,
    body: str,
    event_key: str,
    now: datetime,
    reference_at: datetime | None = None,
) -> bool:
    """알림을 남기고, 같은 event_key가 이미 있어 건너뛰었으면 False를 돌려준다."""
    cursor = conn.execute(
        """
        INSERT INTO notifications
            (member_id, usage_id, kind, title, body, reference_at, event_key, created_at)
        VALUES (%(member_id)s, %(usage_id)s, %(kind)s, %(title)s, %(body)s,
                %(reference_at)s, %(event_key)s, %(now)s)
        ON CONFLICT (event_key) DO NOTHING
        """,
        {
            "member_id": member_id,
            "usage_id": usage_id,
            "kind": kind,
            "title": title,
            "body": body,
            "reference_at": reference_at,
            "event_key": event_key,
            "now": now,
        },
    )
    return cursor.rowcount == 1


def list_notifications(
    conn: psycopg.Connection, member_id: int, now: datetime, limit: int = RECENT_LIMIT
) -> list[Notification]:
    """회원의 최근 알림(새 알림부터)."""
    rows = conn.execute(
        _SELECT + "WHERE n.member_id = %(member_id)s ORDER BY n.id DESC LIMIT %(limit)s",
        {"member_id": member_id, "now": now, "limit": limit},
    ).fetchall()
    return [Notification(**row) for row in rows]


def count_unread(conn: psycopg.Connection, member_id: int, now: datetime) -> int:
    """배지 수: 읽지 않았고 효력이 있는 알림 수."""
    row = conn.execute(
        f"SELECT count(*) AS n {_FROM} "
        f"WHERE n.member_id = %(member_id)s AND n.read_at IS NULL AND {_VALID}",
        {"member_id": member_id, "now": now},
    ).fetchone()
    return row["n"]


def mark_read(
    conn: psycopg.Connection, member_id: int, notification_id: int, now: datetime
) -> Notification:
    """회원 본인의 알림 하나를 읽음으로 표시한다. 이미 읽었으면 처음 읽은 시각을 유지한다."""
    updated = conn.execute(
        """
        UPDATE notifications SET read_at = COALESCE(read_at, %(now)s)
        WHERE id = %(id)s AND member_id = %(member_id)s
        RETURNING id
        """,
        {"id": notification_id, "member_id": member_id, "now": now},
    ).fetchone()
    if updated is None:
        raise NotFound("NOTIFICATION_NOT_FOUND", "알림을 찾을 수 없습니다.")
    row = conn.execute(
        _SELECT + "WHERE n.id = %(id)s", {"id": notification_id, "now": now}
    ).fetchone()
    return Notification(**row)


def mark_all_read(conn: psycopg.Connection, member_id: int, now: datetime) -> int:
    """회원의 읽지 않은 알림을 모두 읽음으로 표시하고 바꾼 건수를 돌려준다."""
    return conn.execute(
        "UPDATE notifications SET read_at = %s WHERE member_id = %s AND read_at IS NULL",
        (now, member_id),
    ).rowcount
