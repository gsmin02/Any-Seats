# 0018. 테스트와 CI 전략

- 상태: 채택됨
- 날짜: 2026-12-02
- 출처: D19(테스트·CI). 소유자 지시로 권장안을 적용했습니다.

## 맥락

핵심 규칙(1인 1기록, 시험기간 겹침 금지)은 PostgreSQL 제약에 의존합니다. LLM 응답은 느리고 매번 달라 CI에서 그대로 쓰기 어렵습니다.

## 결정

- 백엔드는 pytest와 실제 PostgreSQL로 단위·API·경계·동시성 테스트를 합니다. CI에서는 PostgreSQL 서비스 컨테이너를 씁니다.
- 프런트엔드는 Vitest와 빌드 검사를 합니다.
- E2E는 STEP 3에서 Playwright(모바일 뷰포트)로 합니다.
- GitHub Actions는 LLM 없이 가짜 LLM으로 돌립니다.
- LLM 평가는 로컬 스크립트로 재고 결과를 [docs/evaluation.md](../evaluation.md)에 남깁니다.

## 검토한 대안

- 테스트에서 SQLite 사용: EXCLUDE·부분 UNIQUE·timestamptz 동작이 달라 제약을 검증할 수 없습니다.
- CI에서 실제 Ollama 실행: 모델 내려받기와 CPU 추론이 느리고 결과가 매번 다릅니다.

## 결과

- 로컬에서 테스트하려면 PostgreSQL이 떠 있어야 합니다.
- LLM 품질 수치는 CI가 아니라 로컬 측정으로 관리합니다.
