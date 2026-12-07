"""명확한 조회 질문에서 도구와 조건을 좁힌다."""

import re

from app.api.seats import SeatConditions

ATTRIBUTES = {"window": "창가|창문", "outlet": "콘센트|전원", "partition": "칸막이"}
AVAILABLE = re.compile(
    r"빈\s*(자리|좌석)|남은\s*(자리|좌석)|잔여석|좌석.*추천|추천.*좌석"
    r"|(자리|좌석)\s*(좀\s*)?(찾아|알려|추천)"
)
HOURS = re.compile(r"(오늘|지금|현재|가까운|다음).*(열|닫|개관|폐관|운영|몇\s*시까지)")
# 빈자리 질문에 함께 붙은 규정 질문("…자리 찾아줘, 연장 규정도")
RULES = re.compile(r"규정|규칙|연장|반납|입실")
MINE = re.compile(r"(내가|나는|저는|제|내)\s*(좌석|자리|이용|배정|지금 쓰는)")
LIBRARY = re.compile(
    r"열람실|도서관|시험기간|야간|좌석|반납|입실|연장|종료 예고|프린터|방학|연중무휴"
    r"|러닝랩|큐브|자료실|출입|대출|빌리|빌릴|빌려"
)
FOLLOW_UP = re.compile(r"자리|몇\s*시|언제|몇\s*시간|그중|그 중|거기서")
FAQ_SECTIONS = (
    (r"열람실.*연중무휴|연중무휴.*열람실|학기.{0,20}방학|방학.{0,20}학기", "[문서 1 §1]"),
    (r"러닝랩|아이리스 플랫폼|크리에이티브 벙커|T&I|카페테리아|커뮤니케이션 필드", "[문서 1 §1]"),
    (r"프린터.*(어느 층|몇 층|위치)|(어느 층|몇 층|위치).*프린터", "[문서 1 §2]"),
    (r"(인포커먼스|메이커|북|디자인|아이디어)\s*큐브|자료실", "[문서 1 §2]"),
    (r"출입|이용증|QR|헤이영|몇\s*권|권수|대출\s*기간", "[문서 1 §3]"),
    (r"한\s*번에.*몇\s*시간|1회.*이용\s*시간", "[문서 2 §1]"),
    (r"입실.*(몇\s*분|언제|마감|기한|알림)", "[문서 2 §2]"),
    (r"(어떻게|몇\s*번|횟수|언제|몇\s*시간).*연장|연장.*(조건|방법|횟수|규정|규칙)", "[문서 2 §3]"),
    (r"종료\s*예고.*(몇\s*분|언제)|반납.*(방법|절차|어떻게)", "[문서 2 §4]"),
    (r"시험\s*기간.*(첫날|마지막 날).*(개방|마감|시각|운영)", "[문서 3 §1]"),
    (r"야간.*(통화|무음|정리|수칙)", "[문서 3 §2]"),
)


def faq_citation(question: str) -> str | None:
    matches = [citation for topic, citation in FAQ_SECTIONS if re.search(topic, question)]
    return matches[0] if len(matches) == 1 else None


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
        query = re.sub(r"입실\s*알림", "입실 확인 알림", message)
        return "search_library_docs", {"query": query}
    return None, {}
