"""테스트 도우미: 손으로 움직이는 시각 공급원과 기본 정책."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.domain.policy import Policy
from app.services.tick import TickResult, run_tick

SEOUL = ZoneInfo("Asia/Seoul")
ADMIN_TOKEN = "test-admin-token"
ADMIN = {"X-Admin-Token": ADMIN_TOKEN}

# ADR 0003의 가정값. 기대값을 코드와 독립적으로 쓰기 위해 리터럴로 둔다.
DEFAULT_POLICY = Policy(
    regular_open=time(7, 0),
    regular_close=time(22, 0),
    usage_duration=timedelta(hours=4),
    checkin_deadline_after=timedelta(minutes=20),
    checkin_reminder_after=timedelta(minutes=10),
    end_reminder_before=timedelta(minutes=30),
    extension_window=timedelta(hours=1),
    extension_length=timedelta(hours=2),
    max_extensions=2,
)


def kst(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0):
    """테스트 기대값을 서울 시각 리터럴로 쓰기 위한 도우미."""
    return datetime(year, month, day, hour, minute, second, tzinfo=SEOUL)


def set_seat_status(db, available: set[str], observed_at: datetime) -> None:
    """available에 든 좌석만 비어 있고 나머지는 사용 중인 현황을 직접 기록한다."""
    db.execute(
        """
        INSERT INTO seat_status (seat_id, occupied, observed_at)
        SELECT id, NOT (seat_no = ANY (%s)), %s FROM seats
        ON CONFLICT (seat_id) DO UPDATE
        SET occupied = EXCLUDED.occupied, observed_at = EXCLUDED.observed_at
        """,
        (sorted(available), observed_at),
    )


@dataclass
class ApiHarness:
    client: TestClient
    time: "FakeTime"

    def tick_at(self, when: datetime) -> TickResult:
        """시각을 when으로 옮기고 정리 작업(tick)을 한 번 실행한다."""
        self.time.set(when)
        app = self.client.app
        return run_tick(app.state.pool, app.state.clock.now())


class FakeTime:
    """Clock의 source로 넣어 테스트가 '실제 시각'을 정한다."""

    def __init__(self, now: datetime):
        self._now = now.astimezone(UTC)

    def __call__(self) -> datetime:
        return self._now

    def set(self, now: datetime) -> None:
        self._now = now.astimezone(UTC)

    def advance(self, **kwargs) -> None:
        self._now += timedelta(**kwargs)
