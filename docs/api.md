# API

자리있니 서버의 API 계약입니다. 경로 목록과 원칙은 [ADR 0015](adr/0015-api-contract.md)에 있습니다. 서버를 띄우면 `/docs`(Swagger UI)에서 같은 계약을 직접 호출해 볼 수 있습니다.

## 공통 규칙

- 주소: app-server는 경로 앞에 접두어를 두지 않습니다. 화면(web, Nginx)을 거칠 때는 `/api`를 붙입니다. 예: `/api/seats` → app-server의 `/seats`.
- 시각: 모든 시각은 서울 시각(`+09:00`)의 ISO 8601 문자열입니다.
- `server_now`: 모든 응답(오류 포함)에 서버 공통 시계의 현재 시각을 넣습니다. 화면의 타이머는 이 값에 맞춥니다([ADR 0007](adr/0007-common-clock.md)).
- 학생 구분: 내 정보(`/me/*`)와 '연장 완료'·'반납 완료'는 `X-Student-No` 헤더(학번 숫자 10자리)로 학생을 구분합니다. 다른 학생의 기록은 404입니다([ADR 0023](adr/0023-usage-api-details.md)).
- 지연 만료: 종료 시각이 지난 활성 기록은 조회·등록·연장·반납 전에 먼저 끝냅니다. 정리 작업(tick)을 기다리지 않습니다.

### 오류 형식

```json
{
  "code": "TOO_EARLY",
  "message": "연장은 17:00부터 할 수 있습니다(종료 18:00).",
  "available_from": "2026-12-02T17:00:00+09:00",
  "server_now": "2026-12-02T14:00:00+09:00"
}
```

- `message`는 화면에 그대로 보여 줄 수 있는 문장이고, 화면은 `code`로 분기합니다.
- 일부 오류는 추가 정보(`available_from`, `closes_at`, `next_opens_at`)를 함께 줍니다.

| 상태 | code | 뜻 |
| --- | --- | --- |
| 401 | `ADMIN_TOKEN_INVALID` | 관리자 토큰이 없거나 다름 |
| 403 | `DEMO_MODE_REQUIRED`, `ADMIN_DISABLED` | DEMO_MODE가 아닐 때 시연 도구를 씀, 관리자 토큰 미설정 |
| 404 | `SEAT_NOT_FOUND`, `USAGE_NOT_FOUND`, `NOTIFICATION_NOT_FOUND`, `EXAM_PERIOD_NOT_FOUND` | 없는 대상이거나 다른 학생의 기록 |
| 404 | `NOT_FOUND` | 없는 경로 |
| 405 | `METHOD_NOT_ALLOWED` | 허용되지 않은 메서드 |
| 409 | 아래 경로별 표 | 규칙 위반 |
| 422 | `INVALID_REQUEST` | 요청 형식 오류(`detail`에 항목별 사유) |

## 상태와 운영 시간

### GET /health

서버와 데이터베이스가 응답하는지 확인합니다. 화면은 `demo_mode`로 시연 도구를 보일지 정합니다.

```json
{"status": "ok", "server_now": "2026-12-02T14:00:00+09:00", "demo_mode": true}
```

### GET /opening-hours

지금 열려 있는지와 첫 폐관 시각입니다([ADR 0004](adr/0004-operating-hours.md)).

| 필드 | 설명 |
| --- | --- |
| `is_open` | 지금 운영 시간인지 |
| `closes_at` | 열려 있으면 첫 폐관 시각, 닫혀 있으면 `null` |
| `next_opens_at` | 닫혀 있으면 다음 개방 시각, 열려 있으면 `null` |
| `regular_hours` | 평소 운영 시간 `{"open": "07:00", "close": "22:00"}` |
| `mode` | `exam`(지금이 관리자가 등록한 시험기간 안) 또는 `regular`(평시) |
| `exam_periods` | 진행 중이거나 앞으로 올 시험기간 `[{"starts_at", "ends_at"}]`(시작 순) |

첫 폐관은 평소 개방 구간과 등록된 시험기간을 합친 연속 구간이 끝나는 시각입니다. 자정을 넘어 이어질 수 있습니다. 규정 문서 [문서 3]은 시험기간 운영의 예시 설명이고, 실제 계산에는 관리자 API로 등록한 기간만 씁니다.

## 좌석

좌석 하나는 아래 모양입니다. `status`는 `available`(빈자리), `occupied`(사용 중), `unknown`(현황 없음), `disabled`(사용 중지) 가운데 하나입니다.

```json
{"seat_no": "105", "x": 1366, "y": 41,
 "window": true, "outlet": true, "partition": false, "status": "available"}
```

`seat_no`는 학교 앱과 같은 좌석 번호이고 화면에는 '105번'처럼 씁니다. `x`·`y`는 학교 앱 배치도에서 잰 좌석 중심 좌표(px)입니다([ADR 0039](adr/0039-real-seat-map.md)).

좌석 응답에는 현황 갱신 정보가 함께 들어갑니다([ADR 0005](adr/0005-seat-status-adapter.md)).

| 필드 | 설명 |
| --- | --- |
| `status_updated_at` | 현황 가운데 가장 오래된 갱신 시각. 읽은 현황이 없으면 `null` |
| `stale` | 갱신한 지 60초가 넘었거나 현황이 없으면 `true` |

### GET /seats

배치도입니다. 좌석 190석 전체와 잔여석 요약을 돌려줍니다. 좌석과 속성은 학교 앱 1층 배치도 기준(2026-12-08 확인)입니다.
창가는 32석, 콘센트는 전 좌석이고 칸막이 좌석은 없습니다. 좌석 현황은 시연용 모의 데이터입니다.

| 필드 | 설명 |
| --- | --- |
| `summary` | `total`, `available`, `available_window`, `available_outlet`, `available_partition` |
| `seats` | 좌석 번호(숫자) 순 전체 좌석 |

### GET /seats/available

조건에 맞는 빈자리를 좌석 번호 순으로 최대 3개 돌려줍니다.

| 쿼리 | 설명 |
| --- | --- |
| `window`, `outlet`, `partition` | `true`면 그 속성이 있는 좌석, `false`면 없는 좌석. 생략하면 따지지 않음 |
| `limit` | 1~3, 기본 3 |

| 필드 | 설명 |
| --- | --- |
| `conditions` | 받은 조건(생략한 조건은 `null`) |
| `matched_count` | 조건에 맞는 빈자리 전체 수 |
| `seats` | 그중 앞의 `limit`개 |
| `warning` | 현황이 오래됐거나 없을 때 보여 줄 안내 문장. 신선하면 `null` |

## 이용 기록

학생이 학교 앱에서 처리한 뒤 누르는 '배정 완료'·'연장 완료'·'반납 완료'를 기록합니다([ADR 0001](adr/0001-guidance-only-role.md)). 이용 기록 하나는 아래 모양입니다.

```json
{
  "id": 1, "seat_no": "A-01", "status": "ACTIVE",
  "started_at": "2026-12-02T14:00:00+09:00",
  "ends_at": "2026-12-02T18:00:00+09:00",
  "checkin_deadline": "2026-12-02T14:20:00+09:00",
  "extension_count": 0, "ended_at": null, "end_reason": null
}
```

- `status`: `ACTIVE`(이용 중) 또는 `ENDED`(끝남)
- `end_reason`: `RETURNED`('반납 완료'), `EXPIRED`(종료 시각 지남), `CLOSED`(폐관으로 끝남)
- `checkin_deadline`: 학교 앱에서 입실 확인을 해야 하는 마감입니다. 등록 20분 뒤(가정값)이고, 종료 시각보다 늦으면 종료 시각입니다(21:50 등록 → 22:00).

### POST /usages — '배정 완료'

본문 `{"student_no": "2026000001", "name": "김자리", "seat_no": "A-01"}`. 성공하면 201과 `{server_now, usage, shortened}`를 돌려주고 '배정 완료' 알림을 남깁니다. `shortened`는 첫 폐관 때문에 4시간보다 짧게 기록했는지입니다.

- 1회 4시간이고, 첫 폐관까지 4시간이 안 남으면 폐관 시각까지로 줄입니다(14:00 → 18:00, 19:30 → 22:00).
- 학번의 회원이 없으면 만들고, 이름은 마지막 입력으로 바꿉니다. 거절된 요청은 회원을 바꾸지 않습니다.

| 상태 | code | 경우 |
| --- | --- | --- |
| 409 | `ACTIVE_USAGE_EXISTS` | 이미 활성 기록이 있음(동시 요청도 1건만 성공). `usage`에 기존 기록의 `id`, `seat_no`, `ends_at` |
| 409 | `SEAT_ALREADY_ASSIGNED` | 다른 학생이 이미 '배정 완료'한 좌석. `alternatives`에 같은 조건의 다른 빈자리 최대 3개(다른 학생이 기록한 좌석 제외) |
| 409 | `USAGE_CHANGED` | 본인의 이전 기록이 등록 도중 끝남. 다시 누르면 기록됨 |
| 409 | `LIBRARY_CLOSED` | 운영 시간이 아님(`next_opens_at` 포함) |
| 409 | `SEAT_DISABLED` | 사용 중지 좌석 |
| 404 | `SEAT_NOT_FOUND` | 없는 좌석 |

### POST /usages/{id}/extend — '연장 완료'

헤더 `X-Student-No`. 인정되면 종료 시각을 2시간 늘리고 `{server_now, usage}`와 '연장 완료' 알림을 남깁니다. 거절 사유는 아래 순서로 판정합니다([ADR 0024](adr/0024-extension-decision-order.md)).

| 순서 | code | 경우 |
| --- | --- | --- |
| 1 | `NOT_ACTIVE` | 이미 끝난 기록 |
| 2 | `EXTENSION_LIMIT` | 이미 2회 연장함 |
| 3 | `NO_EXTRA_TIME` | 이미 폐관 시각까지 이용해 늘어나는 시간이 없음(`closes_at` 포함) |
| 4 | `EXCEEDS_CLOSING` | 연장하면 첫 폐관을 넘음(`closes_at` 포함) |
| 5 | `TOO_EARLY` | 종료 1시간 전보다 이름(`available_from` 포함) |

### POST /usages/{id}/return — '반납 완료'

헤더 `X-Student-No`. 누른 시각으로 기록을 끝내고(`end_reason: RETURNED`) `{server_now, usage}`와 알림을 남깁니다. 이미 끝난 기록이면 409 `NOT_ACTIVE`입니다.

### GET /me/usage

헤더 `X-Student-No`. 내 활성 기록 `{server_now, usage}`입니다. 없으면 `usage`가 `null`입니다.

## 알림

앱은 10초마다 GET /me/notifications를 읽고, 버튼을 누른 직후에도 다시 읽습니다([ADR 0009](adr/0009-in-app-notifications.md), [ADR 0036](adr/0036-notification-latency-intervals.md)). 서버의 정리 작업도 10초마다 돌므로 시간형 알림은 예정 시각부터 최대 20초 안에 보입니다(기기 부하 제외). 알림 하나는 아래 모양입니다.

```json
{
  "id": 2, "kind": "checkin_reminder",
  "title": "학교 앱에서 입실 확인을 해 주세요",
  "body": "A-01석 · 14:20까지 학교 앱에서 입실 확인해 주세요. ...",
  "reference_at": "2026-12-02T14:20:00+09:00",
  "created_at": "2026-12-02T14:10:00+09:00",
  "read_at": null, "valid": true
}
```

| kind | 언제 생기나 | reference_at |
| --- | --- | --- |
| `usage_started` | '배정 완료' | 없음 |
| `checkin_reminder` | 등록 10분 뒤(입실 확인 마감 전까지) | 입실 확인 마감 |
| `end_reminder` | 종료 30분 전(연장할 때마다 새로) | 그때의 종료 시각 |
| `usage_extended` | '연장 완료' | 없음 |
| `usage_ended` | '반납 완료', 만료, 폐관 종료 | 없음 |

- `valid`: 효력입니다. 예고(`reference_at`이 있는 알림)는 기록이 활성이고, 지금이 `reference_at` 전이고, `reference_at`이 기록의 지금 값과 같을 때만 `true`입니다. 예를 들어 연장하면 이전 종료 예고는 `false`가 됩니다([ADR 0025](adr/0025-reminder-timing-and-effect.md)).
- `unread_count`(배지 수): 목록에 보이는 최근 50건 가운데 읽지 않았고 `valid`가 `true`인 알림 수입니다. 목록 밖의 오래된 알림은 배지에 넣지 않습니다.

### GET /me/notifications

헤더 `X-Student-No`. 최근 50건(새 알림부터) `{server_now, unread_count, notifications}`입니다.

### PATCH /me/notifications/{id}/read

헤더 `X-Student-No`. 알림 하나를 읽음으로 표시하고 `{server_now, notification, unread_count}`를 돌려줍니다. 이미 읽었으면 처음 읽은 시각을 유지합니다. 다른 학생의 알림이면 404 `NOTIFICATION_NOT_FOUND`입니다.

### POST /me/notifications/read-all

헤더 `X-Student-No`. 읽지 않은 알림을 모두 읽음으로 표시하고 `{server_now, updated, unread_count}`를 돌려줍니다.

## 관리(ADMIN_TOKEN)

관리자 API는 `X-Admin-Token` 헤더가 환경 변수 `ADMIN_TOKEN`과 같아야 합니다([ADR 0031](adr/0031-admin-exam-period-api.md)). 시연용 보호 장치이며 실제 인증이 아닙니다.

시험기간 하나는 아래 모양입니다. 기간은 [시작, 종료)입니다.

```json
{"id": 1, "starts_at": "2026-12-14T07:00:00+09:00", "ends_at": "2026-12-18T22:00:00+09:00",
 "note": "기말고사", "created_at": "2026-12-02T14:00:00+09:00"}
```

### POST /admin/exam-periods

본문은 날짜 한 쌍 또는 시각 한 쌍 가운데 하나와 선택 항목 `note`(100자 이내)입니다. 성공하면 201과 `{server_now, exam_period}`입니다.

- `{"start_date": "2026-12-14", "end_date": "2026-12-18"}`: 첫날 07:00~마지막 날 22:00
- `{"starts_at": "2026-12-03T22:00:00+09:00", "ends_at": "2026-12-04T08:00:00+09:00"}`: 특별개방처럼 시각을 직접 지정

### GET /admin/exam-periods

등록된 기간 전체를 시작 순으로 `{server_now, exam_periods}`에 담아 돌려줍니다.

### PUT /admin/exam-periods/{id}

기간 범위를 바꿉니다. 본문은 등록과 같고 `{server_now, exam_period}`를 돌려줍니다.

### DELETE /admin/exam-periods/{id}

기간을 지우고 `{server_now, exam_period}`(지운 기간)를 돌려줍니다.

수정·삭제 전에는 바뀐 일정으로 지금의 첫 폐관을 다시 계산합니다. 이용 중인 기록의 종료 시각이 그보다 늦으면 409 `EXAM_PERIOD_IN_USE`로 거절합니다. 응답의 `conflicts`는 충돌 건수, `available_from`은 가장 늦은 종료 시각입니다.

| 상태 | code | 경우 |
| --- | --- | --- |
| 401 | `ADMIN_TOKEN_INVALID` | 헤더가 없거나 값이 다름 |
| 403 | `ADMIN_DISABLED` | 서버에 `ADMIN_TOKEN`이 설정되지 않음 |
| 404 | `EXAM_PERIOD_NOT_FOUND` | 없는 기간 |
| 409 | `EXAM_PERIOD_OVERLAP` | 이미 있는 기간과 겹침(`conflicting_id` 포함) |
| 409 | `EXAM_PERIOD_IN_USE` | 줄이거나 지우면 이용 중인 기록이 폐관 뒤로 남음(`conflicts`, `available_from` 포함) |
| 422 | `INVALID_REQUEST` | 두 쌍을 함께 주거나 한 쌍을 다 주지 않음, 끝이 시작보다 앞섬, 시각에 시간대 없음 |

## 시연 도구(DEMO_MODE 전용)

### POST /demo/clock

시연 시계를 옮깁니다([ADR 0026](adr/0026-demo-clock-api.md)). 본문은 둘 가운데 하나만 줍니다.

- `{"advance_minutes": 10}`: 지금 시각에서 옮길 분(음수면 뒤로)
- `{"set_to": "2026-12-02T17:30:00+09:00"}`: 옮길 시각(시간대 필수)

옮긴 직후 새 시각으로 정리 작업(tick)과 좌석 현황 갱신을 한 번씩 하고 결과를 돌려줍니다. 요청이 겹치면 차례로 처리하므로 연달아 누른 이동이 모두 반영됩니다. tick이나 현황 갱신이 실패해 500을 받아도 시계는 이미 옮겨진 상태이므로, 다시 누르기 전에 GET /health의 `server_now`를 확인합니다.

```json
{
  "server_now": "2026-12-02T14:10:00+09:00",
  "offset_seconds": 600,
  "tick": {"ended": 0, "checkin_reminders": 1, "end_reminders": 0}
}
```

| 상태 | code | 경우 |
| --- | --- | --- |
| 403 | `DEMO_MODE_REQUIRED` | DEMO_MODE가 아님 |
| 409 | `CLOCK_MOVE_TOO_FAR` | `set_to`가 지금에서 7일 넘게 떨어짐 |
| 422 | `INVALID_REQUEST` | 둘 다 주거나 둘 다 없음, `advance_minutes`가 ±7일을 넘음, `set_to`에 시간대 없음 |

### POST /demo/reset

시연 데이터를 처음 상태로 되돌립니다([ADR 0032](adr/0032-demo-tools.md)). 회원·이용 기록·알림·시험기간과 챗봇 대화 기록을 지우고, 시연 시계를 실제 시각으로 돌린 뒤 좌석 현황을 다시 읽습니다. 좌석과 운영 정책 설정은 남깁니다. DEMO_MODE가 아니면 403 `DEMO_MODE_REQUIRED`입니다.

```json
{"server_now": "2026-12-05T14:00:00+09:00", "offset_seconds": 0}
```

## 챗봇

`POST /chat`은 `X-Student-No` 헤더와 JSON 본문 `{"message":"지금 몇 시에 닫아?"}`를
받습니다. 메시지는 공백을 제외하고 1~500자입니다. 학번별로 최근 세 번의 문답을
프로세스 메모리에 보관합니다.

응답에는 `server_now`, `answer`, `fallback`, `citations`, `card`, `tools_used`가 있습니다. 인용은
`[문서 n §m]` 형식이며 `tools_used`는 실제로 성공한 조회 도구 이름의 배열입니다.
추천이 있으면 `card`에 `type: "RECOMMEND_CARD"`, 좌석 1~3개의 `seats`,
학교 앱에서 배정을 마친 다음 누를 버튼 안내 `guidance`가 들어갑니다.
좌석 객체는 `GET /seats/available`과 같은 형식입니다.
근거를 확인하지 못하면 `answer`에 "확인되지 않습니다"를 반환합니다. `fallback`은 그 사유입니다.

| fallback | 경우 | answer |
| --- | --- | --- |
| `no_evidence` | 도구 결과에 근거가 없음 | "확인되지 않습니다" |
| `tool_error` | 조회 도구·모델 호출 실패 | "확인되지 않습니다. 지금은 조회할 수 없습니다. 배치도에서 확인해 주세요." |
| `timeout` | 20초 안에 끝나지 않음 | "확인되지 않습니다. 답변이 늦어지고 있습니다. 배치도에서 확인해 주세요." |

답을 확인했으면 `fallback`은 `null`입니다. 운영 시간 답변은 등록된 시험기간과 평소 운영 시간 가운데 어느 쪽으로 계산했는지 밝힙니다([ADR 0033](adr/0033-fake-llm-mode.md)).

