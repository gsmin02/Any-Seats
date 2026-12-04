"""Ollama의 짧은 질의 지연을 측정합니다. 실행 방법은 docs/evaluation.md를 참고합니다."""

import json
import math
import os
from statistics import mean
from time import perf_counter
from urllib.request import Request, urlopen

MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
URL = os.environ.get("OLLAMA_URL", "http://ollama:11434")
PROMPTS = (
    "인사 한 마디를 한국어로 써 주세요.",
    "창가 자리의 장점을 한 문장으로 말해 주세요.",
    "도서관에서 조용히 해야 하는 이유를 한 문장으로 말해 주세요.",
    "오후 두 시를 24시간제로 적어 주세요.",
    "14시에 시작한 4시간은 몇 시에 끝나나요?",
    "열람실에서 물건을 잃어버렸을 때 할 일 하나를 말해 주세요.",
    "친구에게 자리를 비운다고 한 문장으로 알려 주세요.",
    "도서관에 가져갈 물건 세 가지를 알려 주세요.",
    "한 시간은 몇 분인가요?",
    "책을 빌리는 일을 가리키는 단어 하나를 알려 주세요.",
    "콘센트가 필요한 상황을 한 문장으로 말해 주세요.",
    "18시 30분의 30분 전은 몇 시인가요?",
)


def measure(prompt: str) -> float:
    body = json.dumps(
        {
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "5m",
            "options": {"temperature": 0, "num_predict": 32},
        }
    ).encode()
    request = Request(f"{URL}/api/generate", data=body, headers={"Content-Type": "application/json"})
    start = perf_counter()
    with urlopen(request, timeout=120) as response:
        result = json.load(response)
    latency = perf_counter() - start
    if not result.get("done") or not result.get("response", "").strip():
        raise RuntimeError("Ollama did not return a complete, non-empty response")
    print(f"{latency:.3f}s ({result['eval_count']} tokens)", flush=True)
    return latency


def main() -> None:
    print(f"Model: {MODEL}\nWarm-up:", flush=True)
    measure("안녕하세요를 한 단어로 답해 주세요.")
    print("Samples:", flush=True)
    samples = [measure(prompt) for prompt in PROMPTS]
    p95 = sorted(samples)[math.ceil(len(samples) * 0.95) - 1]
    print(f"n={len(samples)} mean={mean(samples):.3f}s p95={p95:.3f}s")


if __name__ == "__main__":
    main()
