"""공식 페이지에서 확인한 도서관 사실 질문의 근거 절(ADR 0037)."""

import pytest

from app.chat.intent import faq_citation, identify
from app.chat.library import load_passages
from app.config import Settings

OFFICIAL_QUESTIONS = [
    ("1층 러닝랩 좌석은 몇 석이야?", "[문서 1 §1]", "러닝랩 122석"),
    ("3층 북 큐브는 몇 시까지 운영해?", "[문서 1 §2]", "09:00부터 18:00까지"),
    ("도서관 출입은 어떤 앱으로 해?", "[문서 1 §3]", "헤이영 캠퍼스 앱"),
    ("학생은 책을 몇 권까지 빌릴 수 있어?", "[문서 1 §3]", "학생 5책 14일"),
]


@pytest.mark.parametrize(("question", "citation", "fact"), OFFICIAL_QUESTIONS)
def test_official_question_searches_docs_and_cites_section(question, citation, fact):
    assert identify(question, "")[0] == "search_library_docs"
    assert faq_citation(question) == citation


@pytest.mark.parametrize(("question", "citation", "fact"), OFFICIAL_QUESTIONS)
def test_cited_section_holds_the_fact_in_one_official_passage(question, citation, fact):
    passages = load_passages(Settings.library_docs)
    assert any(p.citation == citation and p.official and fact in p.text for p in passages)


def test_existing_facility_questions_keep_their_sections():
    assert faq_citation("1층 일반열람실은 연중무휴야?") == "[문서 1 §1]"
    assert faq_citation("열람실 학기랑 방학 운영 시간 안내가 같아?") == "[문서 1 §1]"
    assert faq_citation("3D 프린터 시설이 어느 층이야?") == "[문서 1 §2]"
