"""STEP 3 최종 측정: 조건 일치율, 좌석 현황 신선도, 시간형 알림 지연.

시연 데이터를 지우므로 발표용 스택에서는 돌리지 않는다(POST /demo/reset).
"""

import argparse
import itertools
import json
import math
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from statistics import mean

KST = timezone(timedelta(hours=9))
CLIENT_POLL_SECONDS = 10  # 화면의 알림 폴링 간격(ADR 0009·0036)
TICK_SECONDS = 10  # 정리 작업 주기(ADR 0008·0036)
NOTIFICATION_TIMEOUT_SECONDS = 120
ATTRIBUTES = ("window", "outlet", "partition")


def request(base: str, method: str, path: str, body=None, headers=None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} → {error.code} {error.read().decode()}") from None


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value)


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * 0.95) - 1]


def condition_match(base: str) -> dict:
    """세 속성(있음·없음·상관없음) 27개 조합의 빈자리 응답을 전체 배치도와 대조한다."""
    passed = []
    for combo in itertools.product((None, True, False), repeat=3):
        wanted = {ATTRIBUTES[i]: value for i, value in enumerate(combo) if value is not None}
        query = urllib.parse.urlencode({k: str(v).lower() for k, v in wanted.items()})
        for _ in range(3):  # 두 요청 사이에 현황이 갱신되면 둘 다 다시 읽는다.
            found = request(base, "GET", f"/seats/available?{query}")
            board = request(base, "GET", "/seats")
            if found["status_updated_at"] == board["status_updated_at"]:
                break
        else:
            raise SystemExit(f"{wanted}: 같은 갱신 시각의 응답을 얻지 못했습니다.")
        expected = {
            seat["seat_no"]
            for seat in board["seats"]
            if seat["status"] == "available"
            and all(seat[key] == value for key, value in wanted.items())
        }
        got = {seat["seat_no"] for seat in found["seats"]}
        exact = all(
            seat["status"] == "available"
            and all(seat[key] == value for key, value in wanted.items())
            for seat in found["seats"]
        )
        complete = found["matched_count"] == len(expected) and got <= expected
        passed.append(exact and complete)
        count = found["matched_count"]
        print(json.dumps({"conditions": wanted, "matched_count": count, "ok": passed[-1]}))
    return {"condition_match": f"{sum(passed)}/{len(passed)}"}


def freshness(base: str, seconds: int, interval: float) -> dict:
    """현황 갱신 시각과 서버 시각의 차이를 일정 간격으로 표본 추출한다."""
    ages = []
    missing = 0  # 현황을 아직 한 번도 읽지 못한 표본(status_updated_at이 null)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        board = request(base, "GET", "/seats")
        if board["status_updated_at"] is None:
            missing += 1
        else:
            age = parse(board["server_now"]) - parse(board["status_updated_at"])
            ages.append(age.total_seconds())
        time.sleep(interval)
    if not ages:
        raise SystemExit("좌석 현황 갱신 시각이 있는 표본이 없습니다.")
    return {
        "freshness_samples": len(ages),
        "freshness_missing": missing,
        "freshness_mean_s": round(mean(ages), 1),
        "freshness_max_s": round(max(ages), 1),
        "freshness_over_60s": sum(age > 60 for age in ages),
    }


def notification_delay(base: str, samples: int, lead: float) -> dict:
    """입실 확인 알림 예정 시각(배정 10분 뒤)부터 API에 보이기까지의 지연을 잰다.

    시계를 예정 시각 lead초 전으로 옮긴 뒤 실제 시간이 흐르게 두고, 0.5초 간격으로 알림을 읽는다.
    표본이 정리 작업 주기에 맞물리지 않도록 매번 0~TICK_SECONDS초를 무작위로 기다린 뒤 시작한다.
    화면 표시 최악 추정은 API 반영 최대에 화면 폴링 간격을 더한 값이다.
    """
    delays = []
    for index in range(samples):
        time.sleep(random.uniform(0, TICK_SECONDS))
        student = f"20269{index:05d}"
        seats = request(base, "GET", "/seats/available")["seats"]
        if not seats:
            raise SystemExit("빈자리가 없어 알림 지연을 잴 수 없습니다.")
        started = request(
            base,
            "POST",
            "/usages",
            {"student_no": student, "name": "측정학생", "seat_no": seats[0]["seat_no"]},
        )["usage"]
        due = parse(started["started_at"]) + timedelta(minutes=10)
        before = (due - timedelta(seconds=lead)).isoformat()
        request(base, "POST", "/demo/clock", {"set_to": before})
        headers = {"X-Student-No": student}
        give_up = time.monotonic() + NOTIFICATION_TIMEOUT_SECONDS
        while True:
            inbox = request(base, "GET", "/me/notifications", headers=headers)
            if any(n["kind"] == "checkin_reminder" for n in inbox["notifications"]):
                delay = (parse(inbox["server_now"]) - due).total_seconds()
                break
            if time.monotonic() > give_up:
                raise SystemExit(f"{student}: 제한 시간 안에 알림이 없습니다.")
            time.sleep(0.5)
        request(base, "POST", f"/usages/{started['id']}/return", headers=headers)
        delays.append(delay)
        print(json.dumps({"sample": index + 1, "api_delay_s": round(delay, 1)}))
    return {
        "notification_samples": len(delays),
        "notification_api_mean_s": round(mean(delays), 1),
        "notification_api_max_s": round(max(delays), 1),
        "notification_api_p95_s": round(p95(delays), 1),
        "notification_display_max_s": round(max(delays) + CLIENT_POLL_SECONDS, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8080/api")
    parser.add_argument("--freshness-seconds", type=int, default=180)
    parser.add_argument("--notification-samples", type=int, default=10)
    args = parser.parse_args()

    request(args.base, "POST", "/demo/reset")
    today = datetime.now(KST).date().isoformat()
    request(args.base, "POST", "/demo/clock", {"set_to": f"{today}T14:00:00+09:00"})
    summary = condition_match(args.base)
    summary |= freshness(args.base, args.freshness_seconds, 5)
    load_before = os.getloadavg()
    summary |= notification_delay(args.base, args.notification_samples, 5)
    load_after = os.getloadavg()
    # 정리 작업이 늦어지는 주원인인 기기 부하(1·5·15분 평균)를 함께 남긴다.
    summary |= {
        "load_avg_before": [round(v, 1) for v in load_before],
        "load_avg_after": [round(v, 1) for v in load_after],
    }
    print(json.dumps({"summary": summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()
