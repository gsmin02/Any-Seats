# 0027. 프런트엔드 개발 도구

- 상태: 채택됨. 알림 폴링 주기는 [0036](0036-notification-latency-intervals.md)에서 15초 → 10초로 개정
- 날짜: 2026-12-04
- 출처: STEP 1 작업자 결정. [0013](0013-frontend-stack-design.md)의 스택(React + Vite + TypeScript + Tailwind CSS + shadcn/ui)을 구현하면서 정한 세부입니다.

## 맥락

스택은 정해졌지만 버전, 코드 검사, 서버 상태 관리, 라우팅, 테스트 도구는 정해지지 않았습니다. CI는 프런트엔드에 lint·typecheck·test·build를 돌립니다([0018](0018-test-ci-strategy.md)). 화면은 알림과 내 이용을 주기적으로 다시 읽고, 버튼을 누른 직후에도 갱신해야 합니다([0009](0009-in-app-notifications.md)).

## 결정

| 구분 | 선택 |
| --- | --- |
| 시작 템플릿 | create-vite 9.4의 react-ts(Vite 8, React 19, TypeScript 7) |
| 코드 검사 | oxlint(템플릿 기본), 경고도 실패로 처리. shadcn/ui가 만든 컴포넌트에만 Fast Refresh 규칙을 끔 |
| 타입 검사 | `tsc -b` |
| UI 컴포넌트 | shadcn/ui CLI 4.24(radix 기반, nova 프리셋). 필요한 컴포넌트만 `src/components/ui`에 둠 |
| 색·글꼴 | `src/index.css`의 토큰을 틸 그린·짙은 색·배경색으로 바꿈. 다크 모드는 쓰지 않음 |
| 서버 상태 | TanStack Query. 알림·내 이용 15초, 좌석 30초, 운영 시간 60초마다 다시 읽고, 버튼 직후 무효화 |
| 라우팅 | React Router 8. `/`(홈), `/map`(배치도), `/chat`(챗봇), `/me`(내 이용) |
| 글꼴 파일 | pretendard npm 패키지의 동적 서브셋을 빌드에 포함 |
| 버튼 결과 안내 | sonner(shadcn/ui 토스트) |
| 테스트 | Vitest + Testing Library(jsdom). fetch를 경로별 가짜 응답으로 바꿔 화면을 검증 |
| 서버 시각 | 응답마다 `server_now`로 기기 시계와의 차이를 맞추고, 타이머와 상대 시각을 이 값으로 계산 |

## 검토한 대안

- ESLint + typescript-eslint: typescript-eslint가 TypeScript 7을 아직 지원하지 않습니다(peer: `typescript <6.1`).
- TypeScript를 5.x로 낮춤: 템플릿과 어긋나고, 얻는 것은 lint 규칙 몇 개뿐입니다.
- useEffect와 setInterval로 직접 폴링: 화면 여러 곳이 같은 데이터를 쓰므로 캐시와 무효화를 직접 만들게 됩니다.
- 탭을 상태로만 전환(라우터 없음): 주소로 화면을 열 수 없어 스크린샷, E2E(STEP 3), 관리자 화면(/admin)이 불편합니다.
- Pretendard CDN: 시연 장소에 인터넷이 없으면 글꼴이 바뀝니다.

## 결과

- 빌드 결과에 글꼴 서브셋 파일 92개가 들어갑니다. 브라우저는 화면에 쓰인 글자가 든 파일만 받습니다.
- 기기 시계가 틀려도 타이머는 서버 시각을 따릅니다. 시연 시계를 옮기면 다음 응답(최대 15초 뒤)부터 타이머가 따라갑니다.
- typescript-eslint가 TypeScript 7을 지원하면 lint 도구를 다시 검토합니다.
- 개정(2026-12-07): 알림 폴링 주기를 10초로 줄였습니다. 내 이용은 15초 그대로입니다([0036](0036-notification-latency-intervals.md)).
