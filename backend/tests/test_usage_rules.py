"""이용 기록 규칙(ADR 0003·0024): '배정 완료' 시각 계산과 '연장 완료' 판정."""

import pytest

from app.domain.opening_hours import Interval
from app.domain.usage_rules import plan_extension, plan_usage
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


def extend(now, ends_at, *, count=0, status="ACTIVE", exams=()):
    return plan_extension(
        status=status,
        ends_at=ends_at,
        extension_count=count,
        now=now,
        policy=DEFAULT_POLICY,
        exams=list(exams),
    )


def rejection(now, ends_at, **kwargs) -> RuleViolation:
    with pytest.raises(RuleViolation) as caught:
        extend(now, ends_at, **kwargs)
    return caught.value


def test_extension_adds_two_hours_from_one_hour_before_end():
    assert extend(kst(2026, 12, 2, 17, 0), kst(2026, 12, 2, 18, 0)) == kst(2026, 12, 2, 20, 0)


def test_extension_before_the_window_is_too_early():
    rejected = rejection(kst(2026, 12, 2, 16, 59, 59), kst(2026, 12, 2, 18, 0))
    assert rejected.code == "TOO_EARLY"
    assert rejected.extra == {"available_from": kst(2026, 12, 2, 17, 0)}
    assert "17:00" in rejected.message


def test_extension_is_allowed_up_to_two_times():
    assert extend(kst(2026, 12, 2, 19, 0), kst(2026, 12, 2, 20, 0), count=1) == kst(
        2026, 12, 2, 22, 0
    )
    rejected = rejection(kst(2026, 12, 2, 21, 0), kst(2026, 12, 2, 22, 0), count=2)
    assert rejected.code == "EXTENSION_LIMIT"


def test_extension_ending_exactly_at_closing_is_allowed():
    assert extend(kst(2026, 12, 2, 19, 30), kst(2026, 12, 2, 20, 0)) == kst(2026, 12, 2, 22, 0)


def test_extension_past_closing_is_rejected():
    rejected = rejection(kst(2026, 12, 2, 20, 30), kst(2026, 12, 2, 21, 0))
    assert rejected.code == "EXCEEDS_CLOSING"
    assert rejected.extra == {"closes_at": kst(2026, 12, 2, 22, 0)}


def test_extension_that_adds_no_time_is_rejected():
    rejected = rejection(kst(2026, 12, 2, 21, 30), kst(2026, 12, 2, 22, 0))
    assert rejected.code == "NO_EXTRA_TIME"


def test_ended_usage_cannot_be_extended():
    rejected = rejection(kst(2026, 12, 2, 17, 0), kst(2026, 12, 2, 18, 0), status="ENDED")
    assert rejected.code == "NOT_ACTIVE"


@pytest.mark.parametrize(
    ("ends_at", "count", "code"),
    [
        (kst(2026, 12, 2, 18, 0), 2, "EXTENSION_LIMIT"),
        (kst(2026, 12, 2, 22, 0), 0, "NO_EXTRA_TIME"),
        (kst(2026, 12, 2, 21, 0), 0, "EXCEEDS_CLOSING"),
    ],
)
def test_reasons_that_never_resolve_come_before_too_early(ends_at, count, code):
    assert rejection(kst(2026, 12, 2, 14, 0), ends_at, count=count).code == code


def test_extension_runs_past_regular_closing_during_exam_period():
    exam = Interval(kst(2026, 12, 2, 7, 0), kst(2026, 12, 4, 22, 0))
    new_end = extend(kst(2026, 12, 2, 22, 30), kst(2026, 12, 2, 23, 0), exams=[exam])
    assert new_end == kst(2026, 12, 3, 1, 0)
