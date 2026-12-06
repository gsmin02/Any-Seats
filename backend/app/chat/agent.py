"""LangChain 에이전트와 읽기 전용 MCP 연결."""

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.chat.fake import FakeChatModel
from app.chat.intent import FOLLOW_UP, RULES, faq_citation, identify
from app.config import Settings

PROMPT = (
    "1층 일반열람실 안내. 생략한 조건만 이전 문답에서 가져오세요. "
    "빈자리·현재 운영·내 이용은 매번 조회하고, 규정은 검색해 [문서 n §m]을 골라 주세요. "
    "공식 안내와 시연 기준을 구분하세요. 학교 앱에서 배정 후 '배정 완료'를 안내하세요. "
    "직접 처리했다고 말하지 마세요. 근거가 없으면 '확인되지 않습니다'. 최대 네 문장."
)


@asynccontextmanager
async def connect_tools(settings: Settings) -> AsyncIterator[ClientSession]:
    assert settings.reader_database_url
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.chat.mcp_server"],
        env={
            "DATABASE_URL": "",
            "READER_DATABASE_URL": settings.reader_database_url,
            "READONLY_DB_PASSWORD": "",
            "LIBRARY_DOCS": str(settings.library_docs),
            "OLLAMA_URL": settings.ollama_url,
            "LLM_MODE": settings.llm_mode,
        },
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield session


class LibraryAgent:
    def __init__(self, session: ClientSession, model: BaseChatModel):
        self.session = session
        self.model = model

    @classmethod
    def from_settings(cls, session: ClientSession, settings: Settings) -> "LibraryAgent":
        if settings.llm_mode == "fake":
            return cls(session, FakeChatModel())
        model = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_url,
            temperature=0,
            num_ctx=4096,
            num_predict=130,
            client_kwargs={"timeout": 18},
        )
        return cls(session, model)

    async def answer(
        self, messages: list[dict[str, str]], student_no: str, now: datetime
    ) -> tuple[str, dict[str, dict[str, Any]]]:
        results: dict[str, dict] = {}

        async def call(name: str, **arguments) -> dict:
            response = await self.session.call_tool(name, arguments)
            if response.isError or response.structuredContent is None:
                raise RuntimeError(f"MCP 도구 호출 실패: {name}")
            results[name] = response.structuredContent
            return response.structuredContent

        async def cite(question: str, query: str) -> str:
            """규정을 검색해 질문의 답이 든 절 인용 하나를 고른다. 근거가 없으면 빈 문자열."""
            matches = await call("search_library_docs", query=query)
            passages = matches["passages"]
            if not passages:
                return ""
            citation = faq_citation(question)
            if citation and any(passage["citation"] == citation for passage in passages):
                return citation
            passages = passages[:3]
            options = "\n".join(
                f"{index}: {passage['text']}" for index, passage in enumerate(passages, 1)
            )
            choice = await self.model.bind(
                format={"type": "integer", "enum": list(range(len(passages) + 1))},
                options={"num_ctx": 4096, "temperature": 0, "num_predict": 6},
                stream=False,
            ).ainvoke(
                [
                    {
                        "role": "system",
                        "content": (
                            "질문의 답이 들어 있는 근거 번호 하나를 출력하세요. "
                            "해당 근거가 없으면 0을 출력하세요."
                        ),
                    },
                    {"role": "user", "content": f"질문: {question}\n{options}"},
                ]
            )
            indexes = {str(index): p["citation"] for index, p in enumerate(passages, 1)}
            return indexes.get(choice.text.strip().rstrip("."), "")

        question = messages[-1]["content"]
        previous_question = messages[-3]["content"] if len(messages) >= 3 else ""
        name, arguments = identify(question, previous_question)
        if name == "search_library_docs":
            return await cite(question, arguments["query"]), results
        if name is not None:
            if name == "get_my_usage_status":
                arguments["student_no"] = student_no
            await call(name, now=now.isoformat(), **arguments)
            # "창가 자리 찾아줘, 연장 규정도"처럼 빈자리와 규정을 함께 물으면 규정도 인용한다.
            # 규정 검색이 실패해도 이미 찾은 빈자리 카드는 보여 준다.
            if name == "find_available_seats" and RULES.search(question):
                try:
                    return await cite(question, question), results
                except Exception:
                    results.pop("search_library_docs", None)
                    return "", results
            return "", results

        if not FOLLOW_UP.search(question):
            return "", results

        @tool
        async def search_library_docs(query: str) -> dict:
            """시설과 좌석 규정, 시험기간 및 야간 이용 수칙을 검색합니다."""
            return await call("search_library_docs", query=query)

        @tool
        async def get_operating_hours() -> dict:
            """지금 열려 있는지, 첫 폐관·다음 개관 시각을 조회합니다."""
            return await call("get_operating_hours", now=now.isoformat())

        @tool
        async def find_available_seats(
            window: bool | None = None,
            outlet: bool | None = None,
            partition: bool | None = None,
        ) -> dict:
            """빈자리를 찾습니다. window=창가, outlet=콘센트, partition=칸막이.
            조건이 필요하면 true, 속성이 없어야 하면 false, 상관없으면 생략합니다.
            """
            return await call(
                "find_available_seats",
                now=now.isoformat(),
                window=window,
                outlet=outlet,
                partition=partition,
            )

        @tool
        async def get_my_usage_status() -> dict:
            """요청한 학생 본인의 좌석 이용 기록과 종료 시각을 조회합니다."""
            return await call("get_my_usage_status", student_no=student_no, now=now.isoformat())

        agent = create_agent(
            self.model,
            tools=[
                search_library_docs,
                get_operating_hours,
                find_available_seats,
                get_my_usage_status,
            ],
            system_prompt=PROMPT,
        )
        result = await agent.ainvoke({"messages": messages}, config={"recursion_limit": 9})
        return result["messages"][-1].text, results
