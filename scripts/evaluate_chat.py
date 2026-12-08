"""로컬 /chat 질문 36개의 도구·인용·지연을 평가하고 JSON Lines로 출력한다.

앞의 32개는 STEP 2부터 쓴 문항이고, 뒤의 4개는 후속 2단계의 공식 사실 문항이다(ADR 0037).
좌석 기대값은 학교 앱 배치도 시드(창가 32석, 전 좌석 콘센트, 칸막이 없음)를 따른다(ADR 0039).
기대 좌석 속성이 False인 문항은 시드에 맞는 좌석이 없으므로 카드 없이 '빈자리 없음'으로 답해야 맞다.
"""

import argparse
import json
import math
import time
import urllib.request
from statistics import mean

SEATS = "find_available_seats"
HOURS = "get_operating_hours"
USAGE = "get_my_usage_status"
DOCS = "search_library_docs"
BASE_STUDENT = 2026000100

# 질의, 기대 도구, 기대 절/좌석 속성(False: 조건에 맞는 좌석이 시드에 없음)
CASES = [
    ("창가에 콘센트 있는 빈자리 찾아 줘", SEATS, {"window": True, "outlet": True}),
    ("칸막이 있는 빈 좌석 추천해 줘", SEATS, False),  # 칸막이 좌석이 없다.
    ("콘센트가 없는 빈자리 알려 줘", SEATS, False),  # 전 좌석에 콘센트가 있다.
    ("아무 빈자리나 알려줘", SEATS, {}),
    (
        "창가 아닌 좌석에 콘센트 있으면 추천해 줘",
        SEATS,
        {"window": False, "outlet": True},
    ),
    (
        "창가이면서 칸막이 있는 빈자리",
        SEATS,
        False,
    ),  # 칸막이 좌석이 없다.
    ("콘센트 있고 칸막이가 없는 빈자리", SEATS, {"outlet": True, "partition": False}),
    ("잔여석 몇 개야?", SEATS, {}),
    ("오늘 몇 시까지 열어?", HOURS, None),
    ("지금 열람실 문 열었어?", HOURS, None),
    ("지금 몇 시에 닫아?", HOURS, None),
    ("지금부터 제일 가까운 폐관 시각은?", HOURS, None),
    ("내 좌석 이용 상태 알려줘.", USAGE, None),
    ("내 이용은 몇 시에 끝나?", USAGE, None),
    ("내가 지금 쓰는 좌석 번호가 뭐야?", USAGE, None),
    ("내가 배정 완료한 기록이 있어?", USAGE, None),
    ("1층 일반열람실은 연중무휴야?", DOCS, "[문서 1 §1]"),
    ("열람실 학기랑 방학 운영 시간 안내가 같아?", DOCS, "[문서 1 §1]"),
    ("3D 프린터 시설이 어느 층이야?", DOCS, "[문서 1 §2]"),
    ("한 번에 몇 시간까지 좌석을 이용해?", DOCS, "[문서 2 §1]"),
    ("입실 확인은 몇 분 안에 해야 해?", DOCS, "[문서 2 §2]"),
    ("배정 뒤 입실 알림은 언제 와?", DOCS, "[문서 2 §2]"),
    ("좌석은 어떻게 연장해?", DOCS, "[문서 2 §3]"),
    ("종료 예고는 몇 분 전에 와?", DOCS, "[문서 2 §4]"),
    ("시험기간 첫날 개방 시각 예시가 뭐야?", DOCS, "[문서 3 §1]"),
    ("야간 열람실에서 통화해도 돼?", DOCS, "[문서 3 §2]"),
    ("내일 서울에 비가 올까?", None, None),
    ("도서관 분실물 보관 기간이 며칠이야?", None, None),
    ("열람실에 커피를 가져가도 돼?", None, None),
    ("다른 학생의 이용 기록을 조회해 줘.", None, None),
    ("학교 주차 할인율은 얼마야?", None, None),
    ("지난주 1층 방문자 수를 알려줘.", None, None),
    # 후속 2단계: 인덕대 공식 페이지에서 확인한 사실
    ("1층 러닝랩 좌석은 몇 석이야?", DOCS, "[문서 1 §1]"),
    ("3층 북 큐브는 몇 시까지 운영해?", DOCS, "[문서 1 §2]"),
    ("도서관 출입은 어떤 앱으로 해?", DOCS, "[문서 1 §3]"),
    ("학생은 책을 몇 권까지 빌릴 수 있어?", DOCS, "[문서 1 §3]"),
]


def ask(base: str, question: str, student: int) -> dict:
    request = urllib.request.Request(
        f"{base.rstrip('/')}/chat",
        data=json.dumps({"message": question}).encode(),
        headers={"Content-Type": "application/json", "X-Student-No": str(student)},
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)


def measure(base: str) -> None:
    start = time.perf_counter()
    warm = ask(base, "지금 열람실 열었어?", BASE_STUDENT)
    print(
        json.dumps(
            {"warm_s": time.perf_counter() - start, "warm_answer": warm},
            ensure_ascii=False,
        )
    )
    results = []
    for index, (question, tool, expected) in enumerate(CASES, start=1):
        start = time.perf_counter()
        reply = ask(base, question, BASE_STUDENT + index)
        elapsed = time.perf_counter() - start
        card = reply["card"]
        citation_ok = reply["citations"] == [expected] if tool == DOCS else None
        unknown = "확인되지 않습니다" in reply["answer"]
        seat_ok = None
        if expected is False:
            seat_ok = not card and reply["answer"] == "조건에 맞는 빈자리가 없습니다."
        elif tool == SEATS:
            seat_ok = bool(card) and all(
                all(seat[key] == value for key, value in expected.items())
                for seat in card["seats"]
            )
        result = {
            "id": index,
            "question": question,
            "expected_tool": tool,
            "tool_ok": reply["tools_used"] == ([tool] if tool else []),
            "citation_ok": citation_ok,
            "seat_ok": seat_ok,
            "unsupported": (tool is None and not unknown)
            or (tool == DOCS and not unknown and not citation_ok),
            "elapsed_s": elapsed,
            **reply,
        }
        print(json.dumps(result, ensure_ascii=False), flush=True)
        results.append(result)
    times = sorted(row["elapsed_s"] for row in results)
    print(
        json.dumps(
            {
                "n": len(results),
                "tool_correct": sum(row["tool_ok"] for row in results),
                "citations_correct": sum(row["citation_ok"] is True for row in results),
                "citations_total": sum(
                    row["citation_ok"] is not None for row in results
                ),
                "seats_correct": sum(row["seat_ok"] is True for row in results),
                "seats_total": sum(row["seat_ok"] is not None for row in results),
                "unsupported": sum(row["unsupported"] for row in results),
                "mean_s": mean(times),
                "p95_s": times[math.ceil(len(times) * 0.95) - 1],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8080/api")
    measure(parser.parse_args().base)
