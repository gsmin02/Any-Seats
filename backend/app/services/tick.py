"""정리 작업(tick, ADR 0008). 15초마다, 그리고 시연 시계를 바꾼 직후 한 번 실행한다.

여러 번 실행해도 결과가 같다. 종료는 아직 활성인 기록에만 적용하고,
알림은 event_key로 한 번만 남는다.
"""

from dataclasses import dataclass
from datetime import datetime

from psycopg_pool import ConnectionPool

from app.services.reminders import send_checkin_reminders, send_end_reminders
from app.services.usages import end_due_usages

TICK_INTERVAL_SECONDS = 15


@dataclass(frozen=True)
class TickResult:
    ended: int
    checkin_reminders: int
    end_reminders: int


def run_tick(pool: ConnectionPool, now: datetime) -> TickResult:
    """종료 시각이 지난 기록을 먼저 끝내고, 남은 활성 기록에 시간형 알림을 보낸다.

    단계마다 따로 확정해 알림 단계가 실패해도 종료 기록은 남는다.
    """
    with pool.connection() as conn:
        with conn.transaction():
            ended = end_due_usages(conn, now)
        with conn.transaction():
            checkin = send_checkin_reminders(conn, now)
            end = send_end_reminders(conn, now)
    return TickResult(ended=ended, checkin_reminders=checkin, end_reminders=end)
