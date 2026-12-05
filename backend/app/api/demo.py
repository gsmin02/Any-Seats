"""시연 도구 API(DEMO_MODE 전용, ADR 0026·0032): 시연 시계 조정과 시연 데이터 초기화."""

import threading
from dataclasses import asdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app.clock import save_demo_offset
from app.errors import Forbidden, RuleViolation
from app.services.seat_status import refresh_seat_status
from app.services.tick import run_tick

# 한 번에 옮길 수 있는 폭. 연도를 잘못 넣어 시계가 수천 년 건너뛰는 일을 막는다.
MAX_MOVE = timedelta(days=7)
_MAX_MINUTES = int(MAX_MOVE.total_seconds() // 60)

# 버튼을 연달아 눌러 요청이 겹쳐도 이동이 빠지거나 저장값과 메모리 시계가 어긋나지 않게 한다.
# 주기 작업도 이 잠금 안에서 시각을 읽어, 옮기기 전 시각으로 초기화 뒤의 데이터를 만들지 않는다.
clock_lock = threading.Lock()

router = APIRouter(prefix="/demo", tags=["시연"])


class ClockChange(BaseModel):
    """advance_minutes(지금 시각에서 옮길 분, 음수면 뒤로)와 set_to(옮길 시각) 중 하나만 준다."""

    advance_minutes: int | None = Field(None, ge=-_MAX_MINUTES, le=_MAX_MINUTES)
    set_to: AwareDatetime | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ClockChange":
        if (self.advance_minutes is None) == (self.set_to is None):
            raise ValueError("advance_minutes와 set_to 가운데 하나만 주세요.")
        return self


class TickView(BaseModel):
    ended: int
    checkin_reminders: int
    end_reminders: int


class ClockResponse(BaseModel):
    server_now: datetime
    offset_seconds: int
    tick: TickView


class ResetResponse(BaseModel):
    server_now: datetime
    offset_seconds: int


def _require_demo_mode(clock) -> None:
    if not clock.demo_mode:
        raise Forbidden(
            "DEMO_MODE_REQUIRED", "시연 모드(DEMO_MODE)에서만 시연 도구를 쓸 수 있습니다."
        )


@router.post("/clock")
def change_clock(change: ClockChange, request: Request) -> ClockResponse:
    """시연 시계를 옮겨 저장하고, 새 시각으로 정리 작업과 좌석 현황 갱신을 한 번씩 한다."""
    state = request.app.state
    clock = state.clock
    _require_demo_mode(clock)
    with clock_lock:
        before = clock.now()
        target = change.set_to or before + timedelta(minutes=change.advance_minutes)
        if abs(target - before) > MAX_MOVE:
            raise RuleViolation(
                "CLOCK_MOVE_TOO_FAR", "시연 시계는 한 번에 7일 안에서만 옮길 수 있습니다."
            )
        offset = clock.offset + (target - before)
        with state.pool.connection() as conn:
            save_demo_offset(conn, offset)
        clock.set_offset(offset)
        now = clock.now()
        # 알림과 종료 기록은 바로 보이게 하고, 건너뛴 시각 탓에 현황이 오래됨으로 보이지 않게 한다.
        result = run_tick(state.pool, now)
        refresh_seat_status(state.pool, state.seat_provider, now)
    return ClockResponse(
        server_now=now,
        offset_seconds=round(offset.total_seconds()),
        tick=TickView(**asdict(result)),
    )


@router.post("/reset")
def reset_demo(request: Request) -> ResetResponse:
    """시연 데이터를 처음 상태로 되돌린다.

    회원·이용 기록·알림·시험기간과 챗봇 대화 기록을 지우고 시연 시계를 실제 시각으로 돌린다.
    좌석과 운영 정책 설정은 그대로 두고, 좌석 현황은 실제 시각으로 다시 읽는다.
    """
    state = request.app.state
    clock = state.clock
    _require_demo_mode(clock)
    with clock_lock:
        with state.pool.connection() as conn:
            conn.execute("TRUNCATE notifications, usages, members, exam_periods RESTART IDENTITY")
            save_demo_offset(conn, timedelta(0))
        clock.set_offset(timedelta(0))
        if chat := getattr(state, "chat", None):
            chat.reset()
        now = clock.now()
        refresh_seat_status(state.pool, state.seat_provider, now)
    return ResetResponse(server_now=now, offset_seconds=0)
