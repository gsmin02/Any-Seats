# 자리있니 (Any Seats?)

> 학생 프로젝트입니다. 학교 공식 서비스가 아니며, 화면과 시연 데이터에는 가상 학번과 가상 이름만 씁니다.

말로 찾고 바로 앉는 도서관 좌석 안내 서비스입니다. 인덕대 도서관 1층 일반열람실 이용자를 초기 대상으로, 모바일 웹에서 빈자리를 찾고 이용 시간을 챙기도록 돕습니다.

좌석은 학교 앱 1층 배치도 기준 190석(2026-12-08 확인)이고, 좌석 번호와 배치도 모양도 학교 앱과 같습니다([ADR 0039](docs/adr/0039-real-seat-map.md)). 창가는 32석, 콘센트는 전 좌석입니다. 좌석 현황(빈자리·이용 중)은 시연용 모의 데이터입니다.

자리있니는 안내형 서비스입니다.

- 자리있니가 맡는 일: 빈자리 찾기·추천, 운영 시간과 규정 답변(근거 인용), 앱 안 알림
- 학생이 학교 앱에서 직접 하는 일: 배정, 입실 확인, 연장, 반납
- 학생은 학교 앱에서 처리한 뒤 자리있니에서 '배정 완료'·'연장 완료'·'반납 완료'를 누릅니다. 자리있니는 그 시각으로 이용 기록과 알림 시각을 계산합니다.

## 화면 요약

모바일 단일 화면(최대 너비 430px)에 하단 탭 4개와 상단 알림 벨을 둡니다.
3분 데모 순서는 [docs/demo.md](docs/demo.md)에, 단계별 화면은 [측정 결과](docs/evaluation.md#step-3--3분-데모-완주)에 있습니다.

<p>
  <img src="docs/screenshots/step-3/01-recommendation.png" alt="챗봇이 창가·콘센트 빈자리 카드와 연장 규정 인용을 함께 보여 주는 화면" width="220">
  <img src="docs/screenshots/step-3/03-already-recorded.png" alt="이미 기록된 좌석을 다시 누르면 기존 기록과 확인 방법을 안내하는 화면" width="220">
  <img src="docs/screenshots/step-3/08-home-exam-mode.png" alt="시험기간 등록 뒤 홈 배지가 시험기간 24시간 개방으로 바뀐 화면" width="220">
  <img src="docs/screenshots/followup-5/map-390.png" alt="학교 앱 배치도와 같은 배치로 좌석 번호를 그린 배치도 화면" width="220">
</p>

| 화면 | 내용 |
| --- | --- |
| 홈 | 운영 상태, 잔여석, 내 이용 타이머 |
| 배치도 | 학교 앱과 같은 좌석 배치·번호(가로·세로 스크롤), 창가 필터, 좌석 선택, '배정 완료' 안내 시트 |
| 챗봇 | 조건 질문 → 추천 카드, 규정 답변과 문서 인용 |
| 내 이용 | 남은 시간, '연장 완료'·'반납 완료' |
| 알림 벨 | 입실 확인 알림, 종료 30분 전 예고. 정리 작업과 화면 모두 10초마다 확인해 예정 시각부터 30초 안에 표시 |
| 관리자(/admin) | 시험기간 등록·삭제, 좌석 현황, 시연 도구 |

## 구조

```mermaid
flowchart LR
    student["학생 휴대폰<br/>모바일 웹"]
    schoolApp["학교 앱<br/>(기존 시스템)"]

    subgraph compose["Docker Compose"]
        web["web<br/>Nginx + React 빌드"]
        app["app-server<br/>FastAPI · 정리 작업 · 챗봇 에이전트"]
        mcp["MCP 조회 도구<br/>(app-server 안 stdio 프로세스)"]
        db[("postgres<br/>좌석 · 이용 기록 · 알림 · 시험기간")]
        llm["ollama<br/>qwen2.5:3b · nomic-embed-text"]
    end

    student --> web
    admin["관리자 브라우저"] -- "/admin" --> web
    web -- "/api" --> app
    app --> db
    app -- "도구 호출" --> mcp
    mcp -- "읽기 전용 계정" --> db
    mcp -- "규정 검색 임베딩" --> llm
    app -- "모호한 질문의 도구·근거 선택" --> llm
    student -. "배정 · 입실 확인 · 연장 · 반납" .-> schoolApp
    app -. "좌석 현황 읽기 전용<br/>(시연은 모의 데이터)" .-> schoolApp
```

서버 안은 화면, API(입력 검증·학번 식별), 서비스(추천 규칙·운영 시간·알림 계산), AI 에이전트(조회 전용 도구), 저장·읽기(PostgreSQL 제약·좌석 현황 어댑터)로 책임을 나눕니다.

## 실행 방법

Docker와 Docker Compose가 필요합니다. 로컬 시연은 저장소 루트에서 시작합니다.

```sh
docker compose up --build --wait
```

[http://localhost:8080](http://localhost:8080)에서 화면을 엽니다. 포트와 시연 모드는
`.env.example`을 `.env`로 복사해 바꿀 수 있습니다. 기본 구성에서는 가상 학번과 이름을 사용해 주세요.
API 계약은 [docs/api.md](docs/api.md)에서 확인할 수 있습니다.

챗봇을 사용하려면 Ollama 대화 모델과 임베딩 모델을 받습니다.

```sh
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull nomic-embed-text
docker compose restart app-server
```

`docker compose down`으로 서비스를 종료해도 PostgreSQL과 Ollama의 데이터는 보존됩니다.
데이터베이스 스키마나 좌석 시드가 바뀐 뒤에는 PostgreSQL 볼륨만 지우고 다시 띄웁니다.
`docker compose down -v`는 받아 둔 Ollama 모델 볼륨까지 지우므로 쓰지 않습니다.

```sh
docker compose down
docker volume rm any-seats_postgres-data
docker compose up --build --wait
```

### 관리자와 시연 도구

- 관리자 화면은 [http://localhost:8080/admin](http://localhost:8080/admin)입니다. `.env`의 `ADMIN_TOKEN`(기본값 `change-me-admin`)을 입력하면 시험기간을 등록할 수 있습니다. 다른 기기에 공개할 때는 반드시 바꿉니다.
- `DEMO_MODE=true`이면 화면 상단에 시연 모드 표시줄이 생깁니다. 여기서 시연 시계를 옮기고 시연 데이터를 초기화합니다.

### Ollama 없이 실행

`LLM_MODE=fake`로 띄우면 Ollama 없이 챗봇 경로를 돌립니다([ADR 0033](docs/adr/0033-fake-llm-mode.md)). 명확한 질문은 같은 답을 주고, 모호한 질문은 확인을 유보합니다.

```sh
LLM_MODE=fake docker compose up --build --wait web
```

### 테스트

저장소 루트에서 실행합니다.

```sh
# 백엔드: 실제 PostgreSQL이 필요합니다(TEST_DATABASE_URL).
(cd backend && uv run pytest)
# 프런트엔드 단위 테스트
(cd frontend && npm test)
# 3분 데모 E2E: 스택을 띄운 뒤 실행합니다. 시연 데이터를 지웁니다.
(cd frontend && npx playwright install chromium && E2E_BASE_URL=http://127.0.0.1:8080 npm run e2e)
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [docs/README.md](docs/README.md) | STEP 1~3 기능 목록(체크박스)과 범위 |
| [docs/demo.md](docs/demo.md) | 3분 데모 순서와 대본 |
| [docs/adr/](docs/adr/) | 설계 결정 기록(ADR) |
| [docs/library/](docs/library/) | 챗봇이 인용하는 규정 문서 3종([문서 1]은 인덕대 공식 페이지 사실, [문서 2]·[문서 3]은 시연 기준안) |
| [docs/open-questions.md](docs/open-questions.md) | 실제 확인이 필요한 사항과 지금 쓰는 가정값 |
| [docs/api.md](docs/api.md) | API 요청·응답 세부 |
| [docs/evaluation.md](docs/evaluation.md) | 품질 목표와 측정 결과 |
