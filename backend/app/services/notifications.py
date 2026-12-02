"""앱 안 알림 기록(ADR 0009).

event_key가 같은 알림은 한 번만 생긴다. 같은 일을 여러 번 처리해도 알림이 늘지 않는다.
"""

from datetime import datetime

import psycopg

from app.clock import SEOUL


def hm(t: datetime) -> str:
    return t.astimezone(SEOUL).strftime("%H:%M")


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
) -> None:
    conn.execute(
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
