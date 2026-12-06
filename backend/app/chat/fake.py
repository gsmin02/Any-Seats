"""가짜 LLM 모드(LLM_MODE=fake, ADR 0033). CI와 E2E가 Ollama 없이 챗봇 경로를 돌게 한다.

명확한 질문은 서버가 도구와 근거를 고르므로 가짜 모델로도 실제와 같은 답을 만든다.
모델에게 근거 번호를 묻거나 모호한 질문을 맡기는 경로는 늘 0(근거 없음)을 받아
"확인되지 않습니다"로 끝난다.
"""

from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import FakeListChatModel


class FakeChatModel(FakeListChatModel):
    responses: list[str] = ["0"]

    def bind_tools(self, tools, **kwargs):
        return self


def fake_embeddings() -> DeterministicFakeEmbedding:
    """규정 검색은 BM25 점수로만 후보를 고르게 된다(난수 벡터는 유사도 기준을 넘지 못한다)."""
    return DeterministicFakeEmbedding(size=256)
