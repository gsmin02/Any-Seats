"""운영 시간과 첫 폐관 계산(ADR 0004).

첫 폐관 = 평소 개방 구간과 시험기간 구간을 합친 연속 개방 구간이 끝나는 시각.
모든 구간은 [시작, 종료)이고 Asia/Seoul 날짜 기준으로 평소 구간을 만든다.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.clock import SEOUL
from app.domain.policy import Policy


@dataclass(frozen=True)
class Interval:
    start: datetime
    end: datetime


def _regular_interval(day: date, policy: Policy) -> Interval:
    return Interval(
        datetime.combine(day, policy.regular_open, tzinfo=SEOUL),
        datetime.combine(day, policy.regular_close, tzinfo=SEOUL),
    )


def open_intervals(
    around: datetime, policy: Policy, exam_periods: Sequence[Interval]
) -> list[Interval]:
    """around 전날부터 마지막 시험기간 다음 날까지의 연속 개방 구간(시간순)."""
    local = around.astimezone(SEOUL)
    last = max([local, *(period.end.astimezone(SEOUL) for period in exam_periods)])
    first_day = local.date() - timedelta(days=1)
    day_count = (last.date() - first_day).days + 2
    candidates = [
        _regular_interval(first_day + timedelta(days=i), policy) for i in range(day_count)
    ]
    candidates.extend(exam_periods)

    merged: list[Interval] = []
    for interval in sorted(candidates, key=lambda iv: iv.start):
        if merged and interval.start <= merged[-1].end:
            merged[-1] = Interval(merged[-1].start, max(merged[-1].end, interval.end))
        else:
            merged.append(interval)
    return merged


def first_closing(t: datetime, policy: Policy, exam_periods: Sequence[Interval]) -> datetime | None:
    """t가 속한 연속 개방 구간이 끝나는 시각. t에 닫혀 있으면 None."""
    for interval in open_intervals(t, policy, exam_periods):
        if interval.start <= t < interval.end:
            return interval.end.astimezone(SEOUL)
    return None


def next_opening(t: datetime, policy: Policy, exam_periods: Sequence[Interval]) -> datetime | None:
    """t 이후 처음 열리는 시각."""
    starts = [iv.start for iv in open_intervals(t, policy, exam_periods) if iv.start > t]
    return min(starts).astimezone(SEOUL) if starts else None
