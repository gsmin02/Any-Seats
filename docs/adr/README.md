# 설계 결정 기록(ADR)

작성 방식은 [0000](0000-record-architecture-decisions.md)에 있습니다. 결정을 바꿀 때는 새 ADR을 쓰고 기존 ADR의 상태만 바꿉니다.

| 번호 | 제목 | 상태 |
| --- | --- | --- |
| [0000](0000-record-architecture-decisions.md) | ADR 작성 방식 | 채택됨 |
| [0001](0001-guidance-only-role.md) | 안내형 역할 분담과 완료 버튼 기록 | 채택됨(앱 이름 표기 개정: 0037, 화면 표기: 0038) |
| [0002](0002-target-and-form.md) | 대상 열람실과 서비스 형태 | 채택됨 |
| [0003](0003-seat-policy-settings.md) | 좌석 정책 수치는 가정값을 설정값으로 둔다 | 채택됨 |
| [0004](0004-operating-hours.md) | 운영 시간과 첫 폐관 계산 | 채택됨 |
| [0005](0005-seat-status-adapter.md) | 좌석 현황 읽기 어댑터와 모의 구현 | 채택됨(좌석 수 개정: 0037·0039) |
| [0006](0006-usage-lifecycle.md) | 이용 기록 상태와 회원별 활성 기록 1건 | 채택됨 |
| [0007](0007-common-clock.md) | 서버 공통 시계 | 채택됨 |
| [0008](0008-cleanup-tick.md) | 정리 작업(tick) | 채택됨(주기 개정: 0036) |
| [0009](0009-in-app-notifications.md) | 앱 안 알림 전달과 효력 판정 | 채택됨(주기 개정: 0036) |
| [0010](0010-local-llm.md) | 로컬 LLM만 사용 | 채택됨 |
| [0011](0011-chatbot-agent-tools.md) | 챗봇 구조: 읽기 전용 도구와 서버 생성 추천 카드 | 채택됨 |
| [0012](0012-rag-documents.md) | 규정 문서 RAG와 절 번호 인용 | 채택됨([문서 1] 출처 개정: 0037) |
| [0013](0013-frontend-stack-design.md) | 프런트엔드 스택과 디자인 기준 | 채택됨(화면 구성 보완: 0038) |
| [0014](0014-simple-identification.md) | 학번 간이 식별과 관리자 토큰 | 채택됨 |
| [0015](0015-api-contract.md) | API 계약 | 채택됨 |
| [0016](0016-data-model.md) | 데이터 모델과 초기화 SQL | 채택됨(좌석 열 개정: 0039) |
| [0017](0017-no-queue-cache.md) | 큐·캐시를 쓰지 않는다 | 채택됨 |
| [0018](0018-test-ci-strategy.md) | 테스트와 CI 전략 | 채택됨 |
| [0019](0019-repository-workflow.md) | 저장소 운영 방식 | 채택됨 |
| [0020](0020-public-repository-protection.md) | 공개 저장소 보호 | 채택됨 |
| [0021](0021-runtime-compose.md) | 런타임과 Compose 구성 | 채택됨 |
| [0022](0022-backend-tooling.md) | 백엔드 개발 도구 | 채택됨 |
| [0023](0023-usage-api-details.md) | 이용 기록 API 세부: 학번 헤더, 오류 형식, 지연 만료 | 채택됨 |
| [0024](0024-extension-decision-order.md) | '연장 완료' 인정 조건과 거절 사유의 순서 | 채택됨 |
| [0025](0025-reminder-timing-and-effect.md) | 시간형 알림의 발송 조건과 효력 판정 | 채택됨 |
| [0026](0026-demo-clock-api.md) | 시연 시계 API 세부 | 채택됨 |
| [0027](0027-frontend-tooling.md) | 프런트엔드 개발 도구 | 채택됨(알림 폴링 개정: 0036) |
| [0028](0028-compose-startup.md) | Compose 기동과 API 프록시 | 채택됨 |
| [0029](0029-hybrid-retrieval.md) | 규정 검색의 순위 결합과 색인 수명 | 채택됨 |
| [0030](0030-chat-tool-routing.md) | 명확한 챗봇 질문의 도구 선택과 근거 답변 | 채택됨 |
| [0031](0031-admin-exam-period-api.md) | 관리자 시험기간 API 세부 | 채택됨 |
| [0032](0032-demo-tools.md) | 시연 도구: 데이터 초기화와 화면 배치 | 채택됨(좌석 수 개정: 0037·0039) |
| [0033](0033-fake-llm-mode.md) | 데모 질문 처리와 가짜 LLM 모드 | 채택됨 |
| [0034](0034-exception-guidance.md) | 예외 상황의 사용자 안내 | 채택됨(문구 보완: 0038) |
| [0035](0035-e2e-playwright.md) | E2E 실행 방식 | 채택됨 |
| [0036](0036-notification-latency-intervals.md) | 시간형 알림 30초 안 표시를 위한 주기 단축 | 채택됨 |
| [0037](0037-induk-library-official-standards.md) | 인덕대 도서관 공식 기준 반영 | 채택됨(시연 좌석 개정: 0039) |
| [0038](0038-conventional-ui-and-microcopy.md) | 관례적 화면 구성과 짧은 문구 | 채택됨(좌석 표기 개정: 0039) |
| [0039](0039-real-seat-map.md) | 학교 앱 좌석 배치도 반영 | 채택됨 |
