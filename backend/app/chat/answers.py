"""도구 응답을 검증하고 모바일 답변과 카드를 만든다."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.api.opening_hours import OpeningHoursResponse
from app.api.seats import AvailableSeatsResponse, SeatView
from app.clock import SEOUL, hm

UNKNOWN = "확인되지 않습니다"
ASSIGNMENT_GUIDANCE = "학교 좌석 앱에서 배정한 뒤 ‘배정 완료’를 눌러 주세요."
CITATION = re.compile(r"\[문서 [123] §\d+\]")


class RecommendationCard(BaseModel):
    type: Literal["RECOMMEND_CARD"] = "RECOMMEND_CARD"
    seats: list[SeatView] = Field(min_length=1, max_length=3)
    guidance: str = ASSIGNMENT_GUIDANCE


# 확인 불가 사유별 안내(발표 v4 17장). 추측하지 않고 다음 행동을 알려 준다.
FALLBACKS = {
    "no_evidence": UNKNOWN,
    "tool_error": f"{UNKNOWN}. 조회 도구가 응답하지 않았습니다. 배치도에서 직접 확인해 주세요.",
    "timeout": f"{UNKNOWN}. 답변이 20초 안에 끝나지 않았습니다. 배치도에서 직접 확인해 주세요.",
}
Fallback = Literal["no_evidence", "tool_error", "timeout"]


class ChatReply(BaseModel):
    server_now: datetime
    answer: str = UNKNOWN
    # 확인 불가로 끝난 사유. 답을 확인했으면 None
    fallback: Fallback | None = None
    citations: list[str] = Field(default_factory=list)
    card: RecommendationCard | None = None
    tools_used: list[str] = Field(default_factory=list)


def local_time(value: datetime) -> str:
    return value.astimezone(SEOUL).strftime("%m월 %d일 %H:%M")


def hours_answer(hours: OpeningHoursResponse) -> str:
    """운영 시간 답변. 관리자가 등록한 시험기간과 평소 운영 시간 가운데 무엇을 썼는지 밝힌다."""
    if hours.closes_at:
        state = f"지금 열려 있습니다. 폐관은 {local_time(hours.closes_at)}입니다."
    elif hours.next_opens_at:
        state = f"지금은 닫혀 있습니다. 다음 개관은 {local_time(hours.next_opens_at)}입니다."
    else:
        return UNKNOWN
    regular = f"{hours.regular_hours.open}~{hours.regular_hours.close}"
    if hours.mode == "exam":
        today = hours.server_now.astimezone(SEOUL).date()
        if hours.closes_at and hours.closes_at.astimezone(SEOUL).date() > today:
            return f"{state} 등록된 시험기간이라 자정을 넘어 연속 개방합니다."
        return f"{state} 등록된 시험기간의 마지막 날이라 오늘은 이 시각에 닫습니다."
    if hours.exam_periods:
        upcoming = local_time(hours.exam_periods[0].starts_at)
        return f"{state} 평소 운영 시간({regular}) 기준이며, 다음 시험기간은 {upcoming}부터입니다."
    return f"{state} 등록된 시험기간이 없어 평소 운영 시간({regular}) 기준입니다."


def render_answer(selection: str, tools: dict[str, dict], now: datetime) -> ChatReply:
    reply = ChatReply(server_now=now, tools_used=list(tools))
    parts = []
    if "find_available_seats" in tools:
        seats = AvailableSeatsResponse.model_validate(tools["find_available_seats"])
        if seats.stale:
            parts.append(f"최신 빈자리는 {UNKNOWN}. {seats.warning or ''}".strip())
        elif seats.seats:
            reply.card = RecommendationCard(seats=seats.seats)
            parts.append(
                f"조건에 맞는 빈자리는 {seats.matched_count}석입니다. {ASSIGNMENT_GUIDANCE}"
            )
        else:
            parts.append("조건에 맞는 빈자리가 없습니다.")
    if "get_operating_hours" in tools:
        parts.append(
            hours_answer(OpeningHoursResponse.model_validate(tools["get_operating_hours"]))
        )
    if "get_my_usage_status" in tools:
        usage = tools["get_my_usage_status"]["usage"]
        if usage:
            end = hm(datetime.fromisoformat(usage["ends_at"]))
            seat = usage["seat_no"]
            parts.append(f"자리있니에 기록된 이용 좌석은 {seat}석입니다. {end}에 끝납니다.")
        else:
            parts.append("자리있니에 현재 이용 중인 기록이 없습니다.")
    if "search_library_docs" in tools:
        selected = set(CITATION.findall(selection))
        for passage in tools["search_library_docs"]["passages"]:
            if passage["citation"] in selected:
                label = "공식 안내" if passage["official"] else "시연 기준"
                _, _, body = passage["text"].partition("\n")
                parts.append(f"{label} {passage['citation']}\n{body.strip()}")
                reply.citations.append(passage["citation"])
                break
    reply.answer = "\n".join(parts) or UNKNOWN
    if reply.answer == UNKNOWN:
        reply.fallback = "no_evidence"
    return reply


def fallback_reply(now: datetime, reason: Fallback) -> ChatReply:
    return ChatReply(server_now=now, answer=FALLBACKS[reason], fallback=reason)
