"""이용 기록 규칙(ADR 0003·0024): '배정 완료' 시각 계산과 '연장 완료' 판정."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.clock import hm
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


def plan_extension(
    *,
    status: str,
    ends_at: datetime,
    extension_count: int,
    now: datetime,
    policy: Policy,
    exams: Sequence[Interval],
) -> datetime:
    """'연장 완료'가 인정되면 새 종료 시각을 돌려주고, 아니면 사유와 함께 거절한다.

    기다려도 풀리지 않는 사유를 먼저 보고, 시점만 이른 경우(TOO_EARLY)는 마지막에 본다.
    그래야 끝내 연장할 수 없는 기록에 "몇 시부터 가능"이라고 안내하지 않는다.
    """
    if status != "ACTIVE":
        raise RuleViolation("NOT_ACTIVE", "이미 끝난 이용 기록은 연장할 수 없습니다.")
    if extension_count >= policy.max_extensions:
        raise RuleViolation(
            "EXTENSION_LIMIT", f"연장은 최대 {policy.max_extensions}회까지 할 수 있습니다."
        )
    closing = first_closing(now, policy, exams)
    if closing is None or ends_at >= closing:
        raise RuleViolation(
            "NO_EXTRA_TIME",
            "이미 폐관 시각까지 이용하므로 연장해도 늘어나는 시간이 없습니다.",
            closes_at=closing,
        )
    new_end = ends_at + policy.extension_length
    if new_end > closing:
        raise RuleViolation(
            "EXCEEDS_CLOSING",
            f"연장하면 폐관 시각 {hm(closing)}을 넘어서 연장할 수 없습니다.",
            closes_at=closing,
        )
    available_from = ends_at - policy.extension_window
    if now < available_from:
        raise RuleViolation(
            "TOO_EARLY",
            f"연장은 {hm(available_from)}부터 할 수 있습니다(종료 {hm(ends_at)}).",
            available_from=available_from,
        )
    return new_end
