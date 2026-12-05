"""명확한 조회 질문에서 도구와 조건을 좁힌다."""

import re

from app.api.seats import SeatConditions

ATTRIBUTES = {"window": "창가|창문", "outlet": "콘센트|전원", "partition": "칸막이"}
AVAILABLE = re.compile(r"빈\s*(자리|좌석)|남은\s*(자리|좌석)|잔여석|좌석.*추천|추천.*좌석")
HOURS = re.compile(r"(오늘|지금|현재|가까운|다음).*(열|닫|개관|폐관|운영)")
MINE = re.compile(r"(내가|나는|저는|제|내)\s*(좌석|자리|이용|배정|지금 쓰는)")
LIBRARY = re.compile(
    r"열람실|도서관|시험기간|야간|좌석|반납|입실|연장|종료 예고|프린터|방학|연중무휴"
)


def seat_conditions(query: str, previous: str = "") -> SeatConditions:
    options = seat_conditions(previous).model_dump() if previous else {}
    for key, words in ATTRIBUTES.items():
        matches = list(re.finditer(rf"(?:{words})(?:가|이|는|은|를|을)?\s*", query))
        if matches:
            tail = query[matches[-1].end() :]
            options[key] = not tail.startswith(("없", "아니", "아닌", "말고", "빼고", "제외"))
    return SeatConditions.model_validate(dict.fromkeys(ATTRIBUTES) | options)


def identify(message: str, previous_question: str) -> tuple[str | None, dict]:
    if MINE.search(message):
        return "get_my_usage_status", {}
    if HOURS.search(message) and not re.search(r"학기|방학|시험기간|입실|연장", message):
        return "get_operating_hours", {}
    previous = previous_question if AVAILABLE.search(previous_question) else ""
    follow_up = previous and (
        re.match(r"(그중|그 중|거기서|그럼)", message)
        or any(re.search(words, message) for words in ATTRIBUTES.values())
    )
    if AVAILABLE.search(message) or follow_up:
        conditions = seat_conditions(message, previous if follow_up else "")
        return "find_available_seats", conditions.model_dump()
    if LIBRARY.search(message):
        return "search_library_docs", {"query": message}
    return None, {}
