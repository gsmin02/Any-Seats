"""FastAPI 앱 팩토리. 실행: uvicorn app.main:create_app --factory"""

import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI
from psycopg_pool import ConnectionPool

from app.api import admin, chat, demo, notifications, opening_hours, seats, usages
from app.api.demo import clock_lock
from app.api.errors import install_error_handlers
from app.background import run_periodically
from app.chat.agent import LibraryAgent, connect_tools
from app.clock import Clock, load_demo_offset
from app.config import Settings
from app.db import create_pool
from app.deps import get_now, get_pool
from app.services.seat_status import (
    REFRESH_INTERVAL_SECONDS,
    MockSeatStatusProvider,
    refresh_seat_status,
)
from app.services.tick import TICK_INTERVAL_SECONDS, run_tick


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    clock = clock or Clock(demo_mode=settings.demo_mode)
    if clock.demo_mode != settings.demo_mode:
        raise ValueError("Clock의 demo_mode가 설정의 DEMO_MODE와 다릅니다.")
    pool = create_pool(settings.database_url)
    seat_provider = MockSeatStatusProvider(pool)

    def refresh_seats() -> None:
        with clock_lock:
            refresh_seat_status(pool, seat_provider, clock.now())

    def tick() -> None:
        with clock_lock:
            run_tick(pool, clock.now())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool.open(wait=True)
        stop = asyncio.Event()
        tasks = []
        try:
            if settings.demo_mode:
                with pool.connection() as conn:
                    clock.set_offset(load_demo_offset(conn))
            if settings.background_jobs:
                tasks.append(
                    asyncio.create_task(
                        run_periodically(
                            REFRESH_INTERVAL_SECONDS, refresh_seats, "좌석 현황 갱신", stop
                        )
                    )
                )
                tasks.append(
                    asyncio.create_task(
                        run_periodically(TICK_INTERVAL_SECONDS, tick, "정리 작업", stop)
                    )
                )
            async with AsyncExitStack() as stack:
                agent = None
                if settings.reader_database_url:
                    session = await stack.enter_async_context(connect_tools(settings))
                    agent = LibraryAgent.from_settings(session, settings)
                app.state.chat = chat.ChatService(agent)
                yield
        finally:
            # 진행 중인 주기 작업이 끝난 뒤에 풀을 닫는다.
            stop.set()
            await asyncio.gather(*tasks, return_exceptions=True)
            pool.close()

    app = FastAPI(title="자리있니 API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock
    app.state.pool = pool
    app.state.seat_provider = seat_provider

    @app.get("/health")
    def health(
        now: Annotated[datetime, Depends(get_now)],
        pool: Annotated[ConnectionPool, Depends(get_pool)],
    ) -> dict:
        with pool.connection() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "server_now": now, "demo_mode": settings.demo_mode}

    install_error_handlers(app)
    app.include_router(opening_hours.router)
    app.include_router(seats.router)
    app.include_router(usages.router)
    app.include_router(notifications.router)
    app.include_router(demo.router)
    app.include_router(chat.router)
    app.include_router(admin.router)
    return app
