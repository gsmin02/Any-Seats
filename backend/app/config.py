"""환경 변수 설정."""

import os
from dataclasses import dataclass


def _flag(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    demo_mode: bool = False
    background_jobs: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.environ["DATABASE_URL"],
            demo_mode=_flag(os.environ.get("DEMO_MODE", "false")),
            background_jobs=_flag(os.environ.get("BACKGROUND_JOBS", "true")),
        )
