"""FastAPI 프로세스 안의 주기 작업."""

import asyncio
import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)


async def run_periodically(interval_seconds: float, job: Callable[[], object], name: str) -> None:
    """job을 interval_seconds마다 스레드에서 실행한다. 한 번 실패해도 다음 주기에 다시 실행한다."""
    while True:
        try:
            await asyncio.to_thread(job)
        except Exception:
            logger.exception("%s 실패", name)
        await asyncio.sleep(interval_seconds)
