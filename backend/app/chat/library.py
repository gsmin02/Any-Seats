"""절 번호를 보존하는 규정 문서 인덱스."""

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings
from rank_bm25 import BM25Okapi

CHUNK_SIZE = 600
OVERLAP = 150


@dataclass(frozen=True)
class Passage:
    citation: str
    text: str
    official: bool


def load_passages(directory: Path) -> list[Passage]:
    passages = []
    for path in sorted(directory.glob("[123]-*.md")):
        number = int(path.name[0])
        sections = re.split(r"^## §(\d+) ", path.read_text(), flags=re.MULTILINE)
        for section, content in zip(sections[1::2], sections[2::2], strict=True):
            content = content.strip()
            for start in range(0, len(content), CHUNK_SIZE - OVERLAP):
                end = start + CHUNK_SIZE
                passages.append(
                    Passage(f"[문서 {number} §{section}]", content[start:end], number == 1)
                )
                if end >= len(content):
                    break
    if not passages:
        raise ValueError("규정 문서에 인용할 절이 없습니다.")
    return passages


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[가-힣]+|[a-zA-Z0-9:]+", text.lower())
    return words + [
        word[index : index + 2]
        for word in words
        if word.isalpha() and not word.isascii()
        for index in range(len(word) - 1)
    ]


def ollama_embeddings(ollama_url: str) -> OllamaEmbeddings:
    return OllamaEmbeddings(
        model="nomic-embed-text", base_url=ollama_url, client_kwargs={"timeout": 15}
    )


class LibraryIndex:
    def __init__(self, directory: Path, embeddings: Embeddings):
        self.passages = load_passages(directory)
        texts = [passage.text for passage in self.passages]
        self.bm25 = BM25Okapi([tokenize(text) for text in texts])
        self.embeddings = embeddings
        vectors = self.embeddings.embed_documents([f"search_document: {t}" for t in texts])
        self.collection = chromadb.EphemeralClient().get_or_create_collection(
            "library", configuration={"hnsw": {"space": "cosine"}}, embedding_function=None
        )
        self.collection.upsert(
            ids=[str(index) for index in range(len(texts))],
            documents=texts,
            embeddings=vectors,
        )

    def search(self, query: str) -> list[Passage]:
        embedding = self.embeddings.embed_query(f"search_query: {query}")
        result = self.collection.query(
            query_embeddings=[embedding], n_results=len(self.passages), include=["distances"]
        )
        keywords = self.bm25.get_scores(tokenize(query))
        scores: dict[int, float] = defaultdict(float)
        # 낮은 유사도의 문서도 벡터 검색에서는 반환되므로 후보를 먼저 거른다.
        for rank, (key, distance) in enumerate(
            zip(result["ids"][0], result["distances"][0], strict=True), start=1
        ):
            index = int(key)
            if distance <= 0.45 or keywords[index] > 0:
                scores[index] += 0.7 / (60 + rank)
        for rank, index in enumerate(
            sorted(range(len(keywords)), key=lambda key: -keywords[key]), start=1
        ):
            if keywords[index] > 0:
                scores[index] += 0.3 / (60 + rank)
        return [self.passages[index] for index in sorted(scores, key=scores.get, reverse=True)[:5]]
