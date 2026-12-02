"""테스트 도우미: 손으로 움직이는 시각 공급원."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo("Asia/Seoul")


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
