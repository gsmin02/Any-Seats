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

from app.config import Settings

PROMPT = """
자리있니는 1층 일반열람실 안내 서비스입니다.
빈자리·조건은 find_available_seats, 현재 운영 시간은 get_operating_hours,
본인 이용은 get_my_usage_status, 시설이나 규정은 search_library_docs로 매번 확인하세요.
이전 대화는 생략한 조건을 이해하는 데만 쓰세요.
학교 앱에서 배정한 뒤 '배정 완료'를 누르도록 안내하세요. 직접 처리했다고 말하지 마세요.
공식 사실과 시연용 가정을 구별하세요. 규정 검색 결과에서 관련 절이 있으면
[문서 n §m]을 골라 출력하세요. 근거가 없거나 범위 밖이면 '확인되지 않습니다'라고
답하세요. 한글 3~4문장 이내로 답하세요.
""".strip()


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
