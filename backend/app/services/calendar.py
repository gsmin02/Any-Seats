"""운영 시간 계산에 필요한 정책과 시험기간을 데이터베이스에서 읽는다."""

from datetime import datetime, timedelta

import psycopg

from app.domain.opening_hours import Interval


def load_exam_periods(conn: psycopg.Connection, now: datetime) -> list[Interval]:
    """now 하루 전 이후에 끝나는 시험기간. 그보다 앞서 끝난 기간은 계산에 영향이 없다."""
    rows = conn.execute(
        "SELECT starts_at, ends_at FROM v_exam_periods WHERE ends_at > %s ORDER BY starts_at",
        (now - timedelta(days=1),),
    ).fetchall()
    return [Interval(row["starts_at"], row["ends_at"]) for row in rows]
