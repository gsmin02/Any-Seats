"""FastAPI 앱 팩토리. 실행: uvicorn app.main:create_app --factory"""

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI
from psycopg_pool import ConnectionPool

from app.api import opening_hours
from app.clock import Clock, load_demo_offset
from app.config import Settings
from app.db import create_pool
from app.deps import get_now, get_pool


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    clock = clock or Clock(demo_mode=settings.demo_mode)
    pool = create_pool(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool.open(wait=True)
        if settings.demo_mode:
            with pool.connection() as conn:
                clock.set_offset(load_demo_offset(conn))
        try:
            yield
        finally:
            pool.close()

    app = FastAPI(title="자리있니 API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock
    app.state.pool = pool

    @app.get("/health")
    def health(
        now: Annotated[datetime, Depends(get_now)],
        pool: Annotated[ConnectionPool, Depends(get_pool)],
    ) -> dict:
        with pool.connection() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "server_now": now, "demo_mode": settings.demo_mode}

    app.include_router(opening_hours.router)
    return app
