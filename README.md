# 자리있니 (Any Seats?)

> 학생 프로젝트입니다. 학교 공식 서비스가 아니며, 화면과 시연 데이터에는 가상 학번과 가상 이름만 씁니다.

말로 찾고 바로 앉는 도서관 좌석 안내 서비스입니다. 인덕대 도서관 1층 일반열람실 이용자를 초기 대상으로, 모바일 웹에서 빈자리를 찾고 이용 시간을 챙기도록 돕습니다.

자리있니는 안내형 서비스입니다.

- 자리있니가 맡는 일: 빈자리 찾기·추천, 운영 시간과 규정 답변(근거 인용), 앱 안 알림
- 학생이 학교 좌석 앱에서 직접 하는 일: 배정, 입실 확인, 연장, 반납
- 학생은 학교 좌석 앱에서 처리한 뒤 자리있니에서 '배정 완료'·'연장 완료'·'반납 완료'를 누릅니다. 자리있니는 그 시각으로 이용 기록과 알림 시각을 계산합니다.

## 화면 요약

모바일 단일 화면(최대 너비 430px)에 하단 탭 4개와 상단 알림 벨을 둡니다.
STEP 1 화면은 [시연 검증 기록](docs/evaluation.md#step-1--화면-검증)에서 볼 수 있습니다.

| 화면 | 내용 |
| --- | --- |
| 홈 | 운영 상태, 잔여석, 내 이용 타이머 |
| 배치도 | 창가·콘센트·칸막이 조건 필터, 좌석 선택, '배정 완료' 안내 시트 |
| 챗봇 | 조건 질문 → 추천 카드, 규정 답변과 문서 인용 |
| 내 이용 | 남은 시간, '연장 완료'·'반납 완료' |
| 알림 벨 | 입실 확인 알림, 종료 30분 전 예고 |

## 구조

```mermaid
flowchart LR
    student["학생 휴대폰<br/>모바일 웹"]
    schoolApp["학교 좌석 앱<br/>(기존 시스템)"]

    subgraph compose["Docker Compose"]
        web["web<br/>Nginx + React 빌드"]
        app["app-server<br/>FastAPI · 정리 작업 · 챗봇"]
        db[("postgres<br/>좌석 · 이용 기록 · 알림")]
        llm["ollama<br/>로컬 LLM"]
    end

    student --> web
    web -- "/api" --> app
    app --> db
    app --> llm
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

## 문서

| 문서 | 내용 |
| --- | --- |
| [docs/README.md](docs/README.md) | STEP 1~3 기능 목록(체크박스)과 범위 |
| [docs/adr/](docs/adr/) | 설계 결정 기록(ADR) |
| [docs/open-questions.md](docs/open-questions.md) | 실제 확인이 필요한 사항과 지금 쓰는 가정값 |
| [docs/api.md](docs/api.md) | API 요청·응답 세부 |
| [docs/evaluation.md](docs/evaluation.md) | 품질 목표와 측정 결과 |
