"""3분 데모 질문의 도구 선택과 답변(ADR 0030·0033)."""

from unittest.mock import AsyncMock

import pytest
from langchain_core.messages import AIMessage
from mcp.types import CallToolResult

from app.api.chat import ChatService
from app.api.opening_hours import OpeningHoursResponse
from app.chat.agent import LibraryAgent
from app.chat.answers import hours_answer
from app.chat.fake import fake_embeddings
from app.chat.intent import faq_citation, identify
from app.chat.library import LibraryIndex
from app.config import Settings
from tests.test_chat_api import NOW, SEAT, STUDENT, FakeToolModel

SEATS = {
    "server_now": NOW.isoformat(),
    "status_updated_at": NOW.isoformat(),
    "stale": False,
    "warning": None,
    "conditions": {"window": True, "outlet": True, "partition": None},
    "matched_count": 4,
    "seats": [SEAT],
}
RULE = {
    "passages": [
        {
            "citation": "[문서 2 §3]",
            "text": "연장\n\n종료 1시간 전부터 2시간씩 최대 2회 연장할 수 있습니다.",
            "official": False,
        }
    ]
}


@pytest.mark.parametrize(
    ("question", "tool"),
    [
        ("창가에 콘센트 있는 자리 찾아줘, 연장 규정도", "find_available_seats"),
        ("칸막이 있는 자리 좀 알려줘", "find_available_seats"),
        ("오늘 몇 시까지 해?", "get_operating_hours"),
        ("지금 몇 시까지 열어?", "get_operating_hours"),
        ("좌석은 어떻게 연장해?", "search_library_docs"),
        ("한 번에 몇 시간까지 좌석을 이용해?", "search_library_docs"),
        ("시험기간 첫날 개방 시각 예시가 뭐야?", "search_library_docs"),
    ],
)
def test_demo_questions_pick_one_tool(question, tool):
    assert identify(question, "")[0] == tool


def test_extension_rule_question_cites_section_3():
    assert faq_citation("창가에 콘센트 있는 자리 찾아줘, 연장 규정도") == "[문서 2 §3]"


def test_seat_and_rule_question_returns_card_and_citation(api):
    session = AsyncMock()

    async def call_tool(name, arguments):
        result = SEATS if name == "find_available_seats" else RULE
        return CallToolResult(content=[], structuredContent=result)

    session.call_tool.side_effect = call_tool
    model = FakeToolModel(responses=[AIMessage(content="0")])
    api.client.app.state.chat = ChatService(LibraryAgent(session, model))
    question = {"message": "창가에 콘센트 있는 자리 찾아줘, 연장 규정도"}
    reply = api.client.post("/chat", headers=STUDENT, json=question).json()

    assert reply["tools_used"] == ["find_available_seats", "search_library_docs"]
    assert reply["card"]["seats"] == [SEAT]
    assert reply["citations"] == ["[문서 2 §3]"]
    assert "조건에 맞는 빈자리는 4석입니다." in reply["answer"]
    assert "시연 기준 [문서 2 §3]" in reply["answer"]
    seat_call = session.call_tool.call_args_list[0]
    assert seat_call.args[1]["window"] is True and seat_call.args[1]["outlet"] is True


def test_seat_card_survives_rule_search_failure(api):
    session = AsyncMock()

    async def call_tool(name, arguments):
        if name == "find_available_seats":
            return CallToolResult(content=[], structuredContent=SEATS)
        return CallToolResult(content=[], structuredContent=None, isError=True)

    session.call_tool.side_effect = call_tool
    model = FakeToolModel(responses=[AIMessage(content="0")])
    api.client.app.state.chat = ChatService(LibraryAgent(session, model))
    question = {"message": "창가에 콘센트 있는 자리 찾아줘, 연장 규정도"}
    reply = api.client.post("/chat", headers=STUDENT, json=question).json()

    assert reply["fallback"] is None
    assert reply["tools_used"] == ["find_available_seats"]
    assert reply["card"]["seats"] == [SEAT]


def hours(**fields) -> OpeningHoursResponse:
    return OpeningHoursResponse.model_validate(
        {
            "server_now": NOW.isoformat(),
            "is_open": True,
            "closes_at": "2026-12-02T22:00:00+09:00",
            "next_opens_at": None,
            "regular_hours": {"open": "07:00", "close": "22:00"},
            **fields,
        }
    )


def test_hours_answer_without_exam_period_says_regular_hours():
    assert hours_answer(hours()) == (
        "지금 열려 있습니다. 폐관은 12월 02일 22:00입니다. "
        "등록된 시험기간이 없어 평소 운영 시간(07:00~22:00) 기준입니다."
    )


def test_hours_answer_during_exam_period():
    period = {"starts_at": "2026-12-02T07:00:00+09:00", "ends_at": "2026-12-06T22:00:00+09:00"}
    answer = hours_answer(hours(mode="exam", closes_at=period["ends_at"], exam_periods=[period]))
    assert answer == (
        "지금 열려 있습니다. 폐관은 12월 06일 22:00입니다. "
        "등록된 시험기간이라 자정을 넘어 연속 개방합니다."
    )


def test_hours_answer_on_last_exam_day_does_not_promise_overnight():
    period = {"starts_at": "2026-11-28T07:00:00+09:00", "ends_at": "2026-12-02T22:00:00+09:00"}
    answer = hours_answer(hours(mode="exam", closes_at=period["ends_at"], exam_periods=[period]))
    assert answer == (
        "지금 열려 있습니다. 폐관은 12월 02일 22:00입니다. "
        "등록된 시험기간의 마지막 날이라 오늘은 이 시각에 닫습니다."
    )


def test_hours_answer_mentions_upcoming_exam_period():
    period = {"starts_at": "2026-12-14T07:00:00+09:00", "ends_at": "2026-12-18T22:00:00+09:00"}
    assert "다음 시험기간은 12월 14일 07:00부터입니다." in hours_answer(
        hours(exam_periods=[period])
    )


def test_tool_failure_and_timeout_explain_why_unknown(api, monkeypatch):
    session = AsyncMock()
    session.call_tool.return_value = CallToolResult(
        content=[], structuredContent=None, isError=True
    )
    model = FakeToolModel(responses=[AIMessage(content="0")])
    api.client.app.state.chat = ChatService(LibraryAgent(session, model))
    failed = api.client.post("/chat", headers=STUDENT, json={"message": "빈자리 찾아줘"}).json()
    assert failed["fallback"] == "tool_error"
    assert failed["answer"].startswith("확인되지 않습니다. 지금은 조회할 수 없습니다.")

    async def slow(name, arguments):
        raise TimeoutError

    session.call_tool.side_effect = slow
    late = api.client.post("/chat", headers=STUDENT, json={"message": "빈자리 찾아줘"}).json()
    assert late["fallback"] == "timeout"
    assert "늦어지고" in late["answer"]


def test_no_evidence_keeps_plain_unknown(api):
    session = AsyncMock()
    session.call_tool.return_value = CallToolResult(content=[], structuredContent={"passages": []})
    api.client.app.state.chat = ChatService(
        LibraryAgent(session, FakeToolModel(responses=[AIMessage(content="0")]))
    )
    reply = api.client.post("/chat", headers=STUDENT, json={"message": "좌석 반납 방법?"}).json()
    assert (reply["answer"], reply["fallback"]) == ("확인되지 않습니다", "no_evidence")


# 챗봇 화면의 추천 질문 칩(ADR 0038). 짧은 문구도 데모 질문과 같은 도구·근거 절로 이어져야 한다.
CHIP_QUESTIONS = [
    ("창가·콘센트 빈자리, 연장 규정", "find_available_seats", "[문서 2 §3]"),
    ("오늘 운영시간", "get_operating_hours", None),
    ("좌석 연장 방법", "search_library_docs", "[문서 2 §3]"),
    ("내 이용 현황", "get_my_usage_status", None),
]


@pytest.mark.parametrize(("question", "tool", "citation"), CHIP_QUESTIONS)
def test_chat_chips_keep_demo_routing(question, tool, citation):
    assert identify(question, "")[0] == tool
    assert faq_citation(question) == citation


def test_seat_chip_asks_window_and_outlet():
    assert identify("창가·콘센트 빈자리, 연장 규정", "")[1] == {
        "window": True,
        "outlet": True,
        "partition": None,
    }


@pytest.mark.parametrize("question", ["창가·콘센트 빈자리, 연장 규정", "좌석 연장 방법"])
def test_rule_chips_find_extension_section_without_embeddings(question):
    """가짜 임베딩(BM25만)으로도 연장 절이 검색 후보에 들어야 가짜 LLM E2E가 인용을 보인다."""
    index = LibraryIndex(Settings.library_docs, fake_embeddings())
    assert "[문서 2 §3]" in [passage.citation for passage in index.search(question)]
