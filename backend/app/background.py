"""FastAPI 프로세스 안의 주기 작업."""

import asyncio
import contextlib
import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)


async def run_periodically(
    interval_seconds: float, job: Callable[[], object], name: str, stop: asyncio.Event
) -> None:
    """stop이 설정될 때까지 job을 interval_seconds마다 스레드에서 실행한다.

    한 번 실패해도 다음 주기에 다시 실행한다. stop이 설정되면 진행 중인 job이 끝난 뒤 멈추므로,
    종료 과정에서 연결 풀을 닫기 전에 이 작업을 기다리면 된다.
    """
    while not stop.is_set():
        try:
            await asyncio.to_thread(job)
        except Exception:
            logger.exception("%s 실패", name)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
