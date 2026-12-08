"""POST /chat은 실제 에이전트 흐름을 사용하고 모델과 MCP 응답만 대체한다."""

from datetime import datetime
from unittest.mock import AsyncMock

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from mcp.types import CallToolResult

from app.api.chat import ChatService
from app.chat.agent import LibraryAgent
from tests.support import kst

STUDENT = {"X-Student-No": "2026000001"}
NOW = kst(2026, 12, 2, 14, 0)
SEAT = {
    "seat_no": "31",
    "x": 967,
    "y": 1065,
    "window": True,
    "outlet": True,
    "partition": False,
    "status": "available",
}


class FakeToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def install_agent(client, name, arguments, result, final):
    model = FakeToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[{"name": name, "args": arguments, "id": "test-call"}],
            ),
            AIMessage(content=final),
        ]
    )
    session = AsyncMock()
    session.call_tool.return_value = CallToolResult(content=[], structuredContent=result)
    client.app.state.chat = ChatService(LibraryAgent(session, model))
    return session


def test_chat_returns_server_card_without_model_seat(api):
    session = install_agent(
        api.client,
        "find_available_seats",
        {"window": True, "outlet": True},
        {
            "server_now": NOW.isoformat(),
            "status_updated_at": NOW.isoformat(),
            "stale": False,
            "warning": None,
            "conditions": {"window": True, "outlet": True, "partition": None},
            "matched_count": 1,
            "seats": [SEAT],
        },
        "Z-99 좌석 배정을 완료했습니다.",
    )
    response = api.client.post("/chat", headers=STUDENT, json={"message": "창가 자리 찾아줘"})
    assert response.status_code == 200
    reply = response.json()
    assert reply["card"]["type"] == "RECOMMEND_CARD"
    assert reply["card"]["seats"] == [SEAT]
    assert "Z-99" not in reply["answer"]
    assert "배정을 완료했습니다" not in reply["answer"]
    assert datetime.fromisoformat(reply["server_now"]) == NOW
    session.call_tool.assert_awaited_once()
    assert session.call_tool.call_args.args[1]["window"] is True


def test_chat_refuses_unretrieved_citation(api):
    install_agent(
        api.client,
        "search_library_docs",
        {"query": "연장"},
        {"passages": [{"citation": "[문서 2 §3]", "text": "연장", "official": False}]},
        "[문서 1 §9]는 연장 규정입니다.",
    )
    reply = api.client.post("/chat", headers=STUDENT, json={"message": "언제인가요?"}).json()
    assert reply["answer"] == "확인되지 않습니다"
    assert reply["citations"] == []
    assert reply["card"] is None


def test_chat_quotes_model_selected_passage_with_source_label(api):
    model = FakeToolModel(responses=[AIMessage(content="1")])
    session = AsyncMock()
    session.call_tool.return_value = CallToolResult(
        content=[],
        structuredContent={
            "passages": [
                {
                    "citation": "[문서 2 §3]",
                    "text": "연장\n\n시연에서는 최대 2번 연장할 수 있습니다.",
                    "official": False,
                }
            ]
        },
    )
    api.client.app.state.chat = ChatService(LibraryAgent(session, model))
    reply = api.client.post("/chat", headers=STUDENT, json={"message": "좌석 연장?"}).json()
    assert reply["citations"] == ["[문서 2 §3]"]
    assert reply["answer"].startswith("시연 기준 [문서 2 §3]")
    assert "최대 2번" in reply["answer"]


def test_chat_quotes_faq_if_the_section_was_retrieved(api):
    model = FakeToolModel(responses=[AIMessage(content="0")])
    session = AsyncMock()
    session.call_tool.return_value = CallToolResult(
        content=[],
        structuredContent={
            "passages": [
                {
                    "citation": "[문서 1 §1]",
                    "text": "운영 시간\n\n1층 일반열람실은 연중무휴입니다.",
                    "official": True,
                }
            ]
        },
    )
    api.client.app.state.chat = ChatService(LibraryAgent(session, model))
    question = {"message": "1층 일반열람실은 연중무휴인가요?"}
    reply = api.client.post("/chat", headers=STUDENT, json=question).json()
    assert reply["citations"] == ["[문서 1 §1]"]
    assert reply["answer"].startswith("공식 안내 [문서 1 §1]")

    session.call_tool.return_value.structuredContent = {"passages": []}
    reply = api.client.post("/chat", headers=STUDENT, json=question).json()
    assert reply["answer"] == "확인되지 않습니다"


def test_chat_followup_preserves_window_condition_and_removes_outlet(api):
    session = install_agent(
        api.client,
        "find_available_seats",
        {},
        {
            "server_now": NOW.isoformat(),
            "status_updated_at": NOW.isoformat(),
            "stale": False,
            "warning": None,
            "conditions": {"window": True, "outlet": False, "partition": None},
            "matched_count": 0,
            "seats": [],
        },
        "",
    )
    for message in ("창가 빈자리 추천해줘", "그중 콘센트 없는 곳은?"):
        api.client.post("/chat", headers=STUDENT, json={"message": message})
    assert session.call_tool.call_args.args[1] == {
        "now": NOW.isoformat(),
        "window": True,
        "outlet": False,
        "partition": None,
    }


def test_chat_binds_student_to_request_and_separates_history(api):
    session = install_agent(
        api.client, "get_my_usage_status", {}, {"usage": None}, "이용 기록 조회"
    )
    body = {"message": "내 이용을 알려줘"}
    first = api.client.post("/chat", headers=STUDENT, json=body).json()
    assert "현재 이용 중인 기록이 없습니다" in first["answer"]
    assert session.call_tool.call_args.args == (
        "get_my_usage_status",
        {"student_no": STUDENT["X-Student-No"], "now": NOW.isoformat()},
    )
    other = {"X-Student-No": "2026000002"}
    api.client.post("/chat", headers=other, json={"message": "다른 질문"})
    history = api.client.app.state.chat.history
    assert history[STUDENT["X-Student-No"]][0]["content"] == body["message"]
    assert history[other["X-Student-No"]][0]["content"] == "다른 질문"


def test_chat_names_my_seat_by_school_app_number(api):
    usage = {"seat_no": "105", "ends_at": "2026-12-02T18:00:00+09:00"}
    install_agent(api.client, "get_my_usage_status", {}, {"usage": usage}, "이용 기록 조회")
    reply = api.client.post("/chat", headers=STUDENT, json={"message": "내 이용을 알려줘"}).json()
    assert reply["answer"] == "자리있니에 기록된 이용 좌석은 105번입니다. 18:00에 끝납니다."


def test_chat_rejects_missing_identity_and_blank_question(api):
    assert api.client.post("/chat", json={"message": "질문"}).status_code == 422
    assert api.client.post("/chat", headers=STUDENT, json={"message": " "}).status_code == 422
