"""POST /chat과 학번별 짧은 대화 기록."""

import asyncio
import logging
from collections import OrderedDict
from datetime import datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, StringConstraints

from app.chat.agent import LibraryAgent
from app.chat.answers import ChatReply, fallback_reply, render_answer
from app.deps import StudentNo, get_now

router = APIRouter(tags=["챗봇"])
logger = logging.getLogger(__name__)
MAX_SESSIONS = 256
MAX_TURNS = 3
CHAT_TIMEOUT = 20


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ChatService:
    def __init__(self, agent: LibraryAgent | None):
        self.agent = agent
        self.history: OrderedDict[str, list[dict[str, str]]] = OrderedDict()

    async def answer(self, message: str, student_no: str, now: datetime) -> ChatReply:
        if self.agent is None:
            return fallback_reply(now, "tool_error")
        question = {"role": "user", "content": message}
        context = self.history.get(student_no, [])
        try:
            async with asyncio.timeout(CHAT_TIMEOUT):
                selection, results = await self.agent.answer([*context, question], student_no, now)
                reply = render_answer(selection, results, now)
        except (TimeoutError, httpx.TimeoutException):
            logger.warning("챗봇 응답 지연", exc_info=True)
            return fallback_reply(now, "timeout")
        except Exception:
            logger.warning("챗봇 조회 실패", exc_info=True)
            return fallback_reply(now, "tool_error")

        # 시연 데이터 초기화가 기록을 통째로 바꿔도 이 요청은 읽은 기록 하나에만 쓴다.
        history = self.history
        turns = history.get(student_no, [])
        response = {"role": "assistant", "content": reply.answer}
        history[student_no] = [*turns, question, response][-2 * MAX_TURNS :]
        history.move_to_end(student_no)
        if len(history) > MAX_SESSIONS:
            history.popitem(last=False)
        return reply

    def reset(self) -> None:
        """대화 기록을 모두 버린다. 진행 중인 요청은 이전 기록에 써서 새 기록에 남지 않는다."""
        self.history = OrderedDict()


@router.post("/chat")
async def chat(
    body: ChatRequest,
    request: Request,
    student_no: StudentNo,
    now: Annotated[datetime, Depends(get_now)],
) -> ChatReply:
    return await request.app.state.chat.answer(body.message, student_no, now)
