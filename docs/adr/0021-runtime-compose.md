# 0021. 런타임과 Compose 구성

- 상태: 채택됨
- 날짜: 2026-12-02
- 출처: D22(런타임). 소유자 지시로 권장안을 적용했습니다.

## 맥락

수업에서 Docker Compose, FastAPI, Ollama를 다뤘습니다. 시연은 노트북 한 대에서 `docker compose up` 한 번으로 재현해야 합니다.

## 결정

- 백엔드는 Python 3.12 + FastAPI, 프런트엔드 빌드는 Node 22 LTS입니다.
- Docker Compose 서비스는 4개입니다.

| 서비스 | 역할 |
| --- | --- |
| web | Nginx + React 빌드(모바일 웹), `/api`를 app-server로 전달 |
| app-server | FastAPI(API·정리 작업·공통 시계), 에이전트, Chroma, FastMCP |
| postgres | 좌석·이용 기록·알림, 초기화 SQL |
| ollama | qwen2.5:3b, nomic-embed-text |

- 패키지 도구 같은 세부 도구는 작업자가 정하고 ADR로 남깁니다.

## 검토한 대안

- 정리 작업·에이전트를 별도 컨테이너로 분리: 걷는 뼈대 규모에 비해 운영 부담이 큽니다.
- n8n 컨테이너 추가: Could로 남겼습니다([0008](0008-cleanup-tick.md)).

## 결과

- 서비스 4개가 한 노트북의 메모리를 나눠 씁니다. Ollama 모델 크기와 CPU 지연을 STEP 1에서 잽니다.
