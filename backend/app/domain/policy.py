"""운영 시간과 좌석 정책 수치(ADR 0003). 값은 library_settings에서 읽는다."""

from dataclasses import dataclass
from datetime import time, timedelta

import psycopg


@dataclass(frozen=True)
class Policy:
    regular_open: time
    regular_close: time
    usage_duration: timedelta
    checkin_deadline_after: timedelta
    checkin_reminder_after: timedelta
    end_reminder_before: timedelta
    extension_window: timedelta
    extension_length: timedelta
    max_extensions: int


def load_policy(conn: psycopg.Connection) -> Policy:
    row = conn.execute(
        """
        SELECT regular_open, regular_close, usage_duration, checkin_deadline_after,
               checkin_reminder_after, end_reminder_before, extension_window,
               extension_length, max_extensions
        FROM v_library_settings
        """
    ).fetchone()
    return Policy(**row)
