# 0015. API 계약

- 상태: 채택됨
- 날짜: 2026-12-02
- 출처: D16(API). 발표 v4의 계약을 기준으로 하며, 세부는 [docs/api.md](../api.md)에 확정합니다.

## 맥락

화면, 챗봇 도구, 테스트가 같은 계약을 따라야 합니다. 안내형([0001](0001-guidance-only-role.md))으로 바뀌면서 계획 v2.0의 예약 API(/reservations)는 이용 기록 API(/usages)로 바뀌었습니다.

## 결정

| 구분 | 경로 | 핵심 |
| --- | --- | --- |
| 좌석 | GET /seats/available | 창가·콘센트·칸막이 조건 → 빈자리 최대 3개와 현황 갱신 시각, 오래되면 경고 |
| 좌석 | GET /seats | 배치도 |
| 챗봇 | POST /chat | 메시지·학번 → 답변·문서 인용·추천 카드, 근거가 없으면 확인 불가 |
| 이용 | POST /usages | '배정 완료': 학번·이름·좌석 → 기록과 알림 생성, 활성 기록이 있으면 409 |
| 이용 | POST /usages/{id}/extend | '연장 완료', 조건을 못 채우면 409와 사유 |
| 이용 | POST /usages/{id}/return | '반납 완료' |
| 이용 | GET /me/usage | 내 활성 이용 |
| 알림 | GET /me/notifications | 내 알림 |
| 알림 | PATCH /me/notifications/{id}/read, POST /me/notifications/read-all | 읽음 처리 |
| 운영 | GET /opening-hours | 운영 시간과 첫 폐관 |
| 관리 | POST·GET·DELETE /admin/exam-periods | 시험기간, 겹치면 409 |
| 시연 | POST /demo/clock, POST /demo/reset | DEMO_MODE 전용. 시계 조정 직후 tick 1회 |

## 검토한 대안

- 계획 v2.0의 /reservations 계열(예약·입실 확인·취소): 안내형에서는 쓰지 않습니다.

## 결과

- 응답에는 server_now를 넣습니다([0007](0007-common-clock.md)).
- 규칙 위반은 409와 사람이 읽을 수 있는 사유로 돌려줍니다.
