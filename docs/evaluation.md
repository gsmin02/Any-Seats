# 측정 결과

자리있니의 품질 목표와 실제 측정값을 기록합니다. 기준에 못 미친 결과와 실패한 측정도 그대로 남깁니다.

## 품질 목표

발표 v4에서 정한 설계 목표입니다. 아래 STEP별 절에 측정값을 채웁니다.

| 지표 | 목표 | 측정 STEP |
| --- | --- | --- |
| 챗봇 응답 시간 | STEP 1 측정 후 기준 확정 | STEP 1, STEP 2 |
| 도구 호출 정확도 | 측정 후 기준 확정 | STEP 2 |
| 근거 없는 규정 답변 | 0건 | STEP 2 |
| 근거 인용률 | 측정 후 기준 확정 | STEP 2, STEP 3 |
| 조건 일치율 | 측정 후 기준 확정 | STEP 3 |
| 좌석 현황 신선도 | 60초 이내 갱신 | STEP 3 |
| 시간형 알림 지연 | 30초 이내 표시 | STEP 3 |

## STEP 1 — Ollama 응답 시간

2026-12-04에 Apple M5의 Docker 환경(10 vCPU, 약 7.75 GiB)에서 Ollama 0.40.19와
`qwen2.5:3b`(`357c53fb659c`, CPU 100%)를 사용했습니다.

모델을 예열한 다음 같은 Compose 네트워크의 app-server에서 짧은 한국어 질의 12개를
차례로 보냈습니다. `/api/generate`의 비스트리밍 요청 시작부터 응답 본문 수신 완료까지를
재었습니다. 출력은 최대 32토큰으로 제한했고, p95는 오름차순에서 `ceil(n × 0.95)`번째 값입니다.

| 유효 표본 | 평균 | p95 | 최솟값 | 예열 요청(제외) |
| ---: | ---: | ---: | ---: | ---: |
| 12건 | 0.949초 | 1.362초 | 0.394초 | 9.242초 |

표본(초)은 질의 순서대로 `0.926, 1.362, 1.190, 0.716, 0.651, 1.227, 0.682, 0.995, 0.394, 0.968, 1.110, 1.168`입니다.
STEP 2에서 검색·도구 호출·답변 생성이 포함된 챗봇 전체 지연과 도구 정확도를 별도로 잽니다.

```sh
docker compose up --wait
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec -T app-server python - < scripts/measure_ollama.py
```

## STEP 1 — 화면 검증

Docker Compose에서 띄운 서비스를 Orca 브라우저의 390×844 모바일 뷰포트로 검증했습니다.
평시 14:00에 가상 학생으로 시작하고, 시연 시계는 `POST /api/demo/clock`으로 옮겼습니다.

| 화면 | 확인 내용 |
| --- | --- |
| [홈](screenshots/step-1/home.png) | 22:00 폐관, 80석 중 잔여석과 현황 갱신 시각 |
| [배정 완료](screenshots/step-1/assignment.png) | 창가·콘센트 조건 검색, A-01석 선택, 학번·이름 입력, 종료 시각 18:00 |
| [입실 확인 알림](screenshots/step-1/reminder.png) | +10분 이동으로 입실 알림 1건, 15초 폴링으로 배지 갱신, 읽음 처리 후 배지 수 감소 |
| [연장 완료](screenshots/step-1/extension.png) | 17:31로 이동해 종료 예고 생성 후 20:00로 연장, 이전 예고 `valid=false` |
| [반납 완료](screenshots/step-1/returned.png) | 내 이용에서 활성 기록이 사라지고 반납 알림이 추가됨 |

백엔드 pytest 155개(실제 PostgreSQL)와 프런트엔드 Vitest 14개가 통과했습니다.
동시 등록 테스트에서는 한 학번의 요청 10건 중 1건이 성공하고 9건이 `409`로 거절됐습니다.

## STEP 2 — 화면 검증

Docker Compose에서 Orca 브라우저의 390×844 모바일 뷰포트로 확인했습니다.
가상 학생으로 창가·콘센트 질문을 보내고 A-01석의 '배정 완료'를 기록했습니다.
시연 시계를 10분 옮겨 새 입실 확인 토스트가 한 번 뜨는 것을 확인했습니다.
알림함에서 '모두 읽음'을 누르자 두 항목의 읽음 버튼과 미읽음 배지가 사라졌습니다.

| 화면 | 확인 내용 |
| --- | --- |
| [추천 카드](screenshots/step-2/recommendation.png) | 조건에 맞는 좌석과 배정 안내 |
| [배정 안내](screenshots/step-2/assignment.png) | 선택 좌석과 학교 앱에서 먼저 처리할 절차 |
| [알림함](screenshots/step-2/inbox.png) | 배정 기록과 새 입실 확인 알림, 모두 읽음 |
| [예고 만료](screenshots/step-2/expired-reminder.png) | 기한이 지난 입실 예고는 알림함에만 남고 새 종료 예고만 미읽음으로 표시 |
