"""서버 공통 시계(ADR 0007).

모든 시각 판단은 Clock.now()에서 시작한다. SQL의 now()는 쓰지 않고 이 값을 인자로 넘긴다.
시연 시계 오프셋은 DEMO_MODE에서만 바꿀 수 있고 library_settings에 저장한다.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

SEOUL = ZoneInfo("Asia/Seoul")


def system_now() -> datetime:
    return datetime.now(UTC)


def hm(t: datetime) -> str:
    """안내 문구에 쓰는 서울 시각 HH:MM."""
    return t.astimezone(SEOUL).strftime("%H:%M")


class DemoModeRequired(Exception):
    """DEMO_MODE가 아닐 때 시계를 바꾸려 하면 발생한다."""


class Clock:
    def __init__(self, *, demo_mode: bool, source: Callable[[], datetime] = system_now):
        self._demo_mode = demo_mode
        self._source = source
        self._offset = timedelta(0)

    @property
    def demo_mode(self) -> bool:
        return self._demo_mode

    @property
    def offset(self) -> timedelta:
        return self._offset

    def now(self) -> datetime:
        return (self._source() + self._offset).astimezone(SEOUL)

    def set_offset(self, offset: timedelta) -> None:
        if not self._demo_mode:
            raise DemoModeRequired
        self._offset = offset


def load_demo_offset(conn: psycopg.Connection) -> timedelta:
    row = conn.execute("SELECT demo_clock_offset FROM library_settings").fetchone()
    return row["demo_clock_offset"]


def save_demo_offset(conn: psycopg.Connection, offset: timedelta) -> None:
    conn.execute("UPDATE library_settings SET demo_clock_offset = %s", (offset,))
