"""테스트 도우미: 손으로 움직이는 시각 공급원과 기본 정책."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.domain.policy import Policy

SEOUL = ZoneInfo("Asia/Seoul")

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
