"""환경 변수 설정."""

import os
from dataclasses import dataclass
from pathlib import Path

from psycopg.conninfo import make_conninfo


def _flag(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    demo_mode: bool = False
    background_jobs: bool = True
    reader_database_url: str | None = None
    admin_token: str | None = None
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    # ollama(기본) 또는 fake(가짜 LLM, CI·E2E용, ADR 0033)
    llm_mode: str = "ollama"
    library_docs: Path = Path(__file__).resolve().parents[2] / "docs" / "library"

    def __post_init__(self) -> None:
        if self.llm_mode not in {"ollama", "fake"}:
            raise ValueError("LLM_MODE는 ollama 또는 fake여야 합니다.")

    @classmethod
    def from_env(cls) -> "Settings":
        reader_url = os.environ.get("READER_DATABASE_URL")
        password = os.environ.get("READONLY_DB_PASSWORD")
        if reader_url and password:
            reader_url = make_conninfo(reader_url, password=password)
        return cls(
            database_url=os.environ["DATABASE_URL"],
            demo_mode=_flag(os.environ.get("DEMO_MODE", "false")),
            background_jobs=_flag(os.environ.get("BACKGROUND_JOBS", "true")),
            reader_database_url=reader_url,
            admin_token=os.environ.get("ADMIN_TOKEN") or None,
            ollama_url=os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"),
            ollama_model=os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
            llm_mode=os.environ.get("LLM_MODE", "ollama"),
            library_docs=Path(os.environ.get("LIBRARY_DOCS", cls.library_docs)),
        )
