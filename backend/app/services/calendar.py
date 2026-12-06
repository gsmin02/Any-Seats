"""운영 시간 계산에 필요한 정책과 시험기간을 데이터베이스에서 읽는다."""

from datetime import datetime, timedelta

import psycopg

from app.domain.opening_hours import Interval


def load_exam_periods(
    conn: psycopg.Connection, now: datetime, *, lock: bool = False
) -> list[Interval]:
    """now 하루 전 이후에 끝나는 시험기간. 그보다 앞서 끝난 기간은 계산에 영향이 없다.

    lock=True면 읽은 기간을 트랜잭션 끝까지 FOR SHARE로 잠근다. 이 기간에 기대어 종료 시각을
    정하는 '배정 완료'·'연장 완료'와 기간을 줄이거나 지우는 관리자 요청이 서로를 기다리게 해,
    관리자가 확인하지 못한 이용 기록이 줄어든 기간에 남지 않게 한다.
    """
    query = "SELECT starts_at, ends_at FROM v_exam_periods WHERE ends_at > %s ORDER BY starts_at"
    if lock:
        query += " FOR SHARE"
    rows = conn.execute(query, (now - timedelta(days=1),)).fetchall()
    return [Interval(row["starts_at"], row["ends_at"]) for row in rows]
