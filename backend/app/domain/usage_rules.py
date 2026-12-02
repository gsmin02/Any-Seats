"""이용 기록 규칙(ADR 0003): '배정 완료' 시각 계산."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.opening_hours import Interval, first_closing, next_opening
from app.domain.policy import Policy
from app.errors import RuleViolation


@dataclass(frozen=True)
class UsagePlan:
    ends_at: datetime
    checkin_deadline: datetime
    shortened: bool  # 첫 폐관 때문에 1회 이용 시간보다 짧아졌는지


def plan_usage(now: datetime, policy: Policy, exams: Sequence[Interval]) -> UsagePlan:
    """1회 이용 시간만큼 쓰되 첫 폐관을 넘지 않는다. 닫혀 있으면 등록할 수 없다."""
    closing = first_closing(now, policy, exams)
    if closing is None:
        opens_at = next_opening(now, policy, exams)
        raise RuleViolation(
            "LIBRARY_CLOSED",
            f"지금은 운영 시간이 아닙니다. {opens_at.month}월 {opens_at.day}일 "
            f"{opens_at:%H:%M}에 다시 엽니다.",
            next_opens_at=opens_at,
        )
    full_end = now + policy.usage_duration
    ends_at = min(full_end, closing)
    return UsagePlan(
        ends_at=ends_at,
        checkin_deadline=min(now + policy.checkin_deadline_after, ends_at),
        shortened=ends_at < full_end,
    )
