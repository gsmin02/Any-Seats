"""이용 기록 규칙(ADR 0003): '배정 완료' 시각 계산."""

import pytest

from app.domain.opening_hours import Interval
from app.domain.usage_rules import plan_usage
from app.errors import RuleViolation
from tests.support import DEFAULT_POLICY, kst


def test_usage_lasts_four_hours_when_closing_is_far():
    plan = plan_usage(kst(2026, 12, 2, 14, 0), DEFAULT_POLICY, [])
    assert plan.ends_at == kst(2026, 12, 2, 18, 0)
    assert plan.checkin_deadline == kst(2026, 12, 2, 14, 20)
    assert plan.shortened is False


def test_usage_is_cut_at_first_closing():
    plan = plan_usage(kst(2026, 12, 2, 19, 30), DEFAULT_POLICY, [])
    assert plan.ends_at == kst(2026, 12, 2, 22, 0)
    assert plan.checkin_deadline == kst(2026, 12, 2, 19, 50)
    assert plan.shortened is True


def test_checkin_deadline_never_passes_the_end():
    plan = plan_usage(kst(2026, 12, 2, 21, 50), DEFAULT_POLICY, [])
    assert plan.checkin_deadline == plan.ends_at == kst(2026, 12, 2, 22, 0)


def test_usage_runs_past_regular_closing_during_exam_period():
    exam = Interval(kst(2026, 12, 2, 7, 0), kst(2026, 12, 4, 22, 0))
    plan = plan_usage(kst(2026, 12, 2, 21, 0), DEFAULT_POLICY, [exam])
    assert plan.ends_at == kst(2026, 12, 3, 1, 0)
    assert plan.shortened is False


@pytest.mark.parametrize(
    ("now", "next_opens_at"),
    [
        (kst(2026, 12, 2, 22, 0), kst(2026, 12, 3, 7, 0)),
        (kst(2026, 12, 2, 23, 30), kst(2026, 12, 3, 7, 0)),
        (kst(2026, 12, 3, 6, 59), kst(2026, 12, 3, 7, 0)),
    ],
)
def test_registration_is_rejected_while_closed(now, next_opens_at):
    with pytest.raises(RuleViolation) as caught:
        plan_usage(now, DEFAULT_POLICY, [])
    assert caught.value.code == "LIBRARY_CLOSED"
    assert caught.value.extra == {"next_opens_at": next_opens_at}
