"""가짜 LLM 모드(ADR 0033): 실제 MCP 서버와 읽기 전용 계정으로 /chat 전체 경로를 돈다.

Ollama 없이도 명확한 데모 질문은 실제와 같은 카드·인용·운영 시간 답을 만들고,
모델이 판단해야 하는 질문은 "확인되지 않습니다"로 끝나야 한다.
"""

from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from tests.support import ADMIN, FakeTime, kst, set_seat_status
from tests.test_readonly_role import reader_connection

STUDENT = {"X-Student-No": "2026000001"}
NOW = kst(2026, 12, 2, 14, 0)


def test_demo_questions_without_ollama(db, database_url):
    set_seat_status(db, {"A-01", "A-07", "B-01"}, NOW)
    with reader_connection(db, database_url) as reader:
        info = reader.info
        reader_url = make_conninfo(database_url, user=info.user, password=info.password)
        settings = Settings(
            database_url=database_url,
            demo_mode=True,
            background_jobs=False,
            reader_database_url=reader_url,
            admin_token=ADMIN["X-Admin-Token"],
            llm_mode="fake",
        )
        clock = Clock(demo_mode=True, source=FakeTime(NOW))
        with TestClient(create_app(settings, clock)) as client:

            def ask(message: str) -> dict:
                response = client.post("/chat", headers=STUDENT, json={"message": message})
                assert response.status_code == 200
                return response.json()

            first = ask("창가에 콘센트 있는 자리 찾아줘, 연장 규정도")
            assert [seat["seat_no"] for seat in first["card"]["seats"]] == ["A-01", "A-07"]
            assert first["citations"] == ["[문서 2 §3]"]

            assert "등록된 시험기간이 없어" in ask("오늘 몇 시까지 해?")["answer"]
            client.post(
                "/admin/exam-periods",
                headers=ADMIN,
                json={"start_date": "2026-12-02", "end_date": "2026-12-06"},
            )
            exam = ask("오늘 몇 시까지 해?")["answer"]
            assert "12월 06일 22:00" in exam
            assert "시험기간" in exam

            assert ask("열람실에 커피를 가져가도 돼?")["answer"].startswith("확인되지 않습니다")
