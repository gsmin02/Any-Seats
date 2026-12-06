"""FastMCP 읽기 전용 도구. 앱 서버가 표준 입출력으로 연결한다."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from app.api.opening_hours import OpeningHoursResponse
from app.api.seats import AvailableSeatsResponse
from app.chat.fake import fake_embeddings
from app.chat.library import LibraryIndex, Passage, ollama_embeddings
from app.chat.queries import LibraryQueries
from app.config import Settings
from app.db import create_pool

logger = logging.getLogger(__name__)
READ_ONLY = ToolAnnotations(readOnlyHint=True)


class LibrarySearchResult(BaseModel):
    passages: list[Passage]


class UsageStatus(BaseModel):
    seat_no: str
    ends_at: datetime
    checkin_deadline: datetime
    extension_count: int


class UsageStatusResult(BaseModel):
    usage: UsageStatus | None


def create_server(settings: Settings) -> FastMCP:
    if not settings.reader_database_url:
        raise ValueError("READER_DATABASE_URL이 필요합니다.")
    pool = create_pool(settings.reader_database_url)
    queries = LibraryQueries(pool)
    index_lock = asyncio.Lock()

    @lru_cache(maxsize=1)
    def build_index() -> LibraryIndex:
        if settings.llm_mode == "fake":
            embeddings = fake_embeddings()
        else:
            embeddings = ollama_embeddings(settings.ollama_url)
        return LibraryIndex(settings.library_docs, embeddings)

    async def get_index() -> LibraryIndex:
        async with index_lock:
            return await asyncio.to_thread(build_index)

    async def warm_index() -> None:
        try:
            await get_index()
        except Exception:
            logger.warning("초기 규정 색인 실패. 검색 요청에서 재시도합니다.", exc_info=True)

    @asynccontextmanager
    async def lifespan(_server):
        pool.open()
        warmup = asyncio.create_task(warm_index())
        try:
            yield
        finally:
            await warmup
            await asyncio.to_thread(pool.close)

    server = FastMCP("Any Seats library", lifespan=lifespan)

    @server.tool(annotations=READ_ONLY)
    async def search_library_docs(query: str) -> LibrarySearchResult:
        """열람실 시설 및 좌석 규정, 시험기간과 야간 수칙을 검색합니다."""
        index = await get_index()
        matches = await asyncio.to_thread(index.search, query)
        return LibrarySearchResult(passages=matches)

    @server.tool(annotations=READ_ONLY)
    async def get_operating_hours(now: datetime) -> OpeningHoursResponse:
        """현재 운영 여부와 첫 폐관 또는 다음 개관 시각을 조회합니다."""
        return await asyncio.to_thread(queries.operating_hours, now)

    @server.tool(annotations=READ_ONLY)
    async def find_available_seats(
        now: datetime,
        window: bool | None = None,
        outlet: bool | None = None,
        partition: bool | None = None,
    ) -> AvailableSeatsResponse:
        """좌석 조건과 일치하는 빈자리 수 및 최대 세 좌석을 조회합니다."""
        return await asyncio.to_thread(
            queries.available_seats, now, window=window, outlet=outlet, partition=partition
        )

    @server.tool(annotations=READ_ONLY)
    async def get_my_usage_status(student_no: str, now: datetime) -> UsageStatusResult:
        """요청한 학생 본인의 현재 이용 기록을 조회합니다."""
        usage = await asyncio.to_thread(queries.my_usage, student_no, now)
        return UsageStatusResult(usage=UsageStatus.model_validate(usage) if usage else None)

    return server


if __name__ == "__main__":
    create_server(Settings.from_env()).run()
