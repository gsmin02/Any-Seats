# 0019. 저장소 운영 방식

- 상태: 채택됨
- 날짜: 2026-12-02
- 출처: D20(저장소 운영). 소유자 지시로 권장안을 적용했습니다.

## 맥락

소유자는 완성까지 개입하지 않고 결과물로 결정을 확인합니다. 작업자가 바뀌어도 무엇을 했고 무엇이 남았는지 저장소만 보고 알 수 있어야 합니다.

## 결정

우아한테크코스 프리코스의 과제 진행 요구사항을 따릅니다.

- 출처: woowacourse/java-baseball-precourse README의 "과제 진행 요구사항", woowacourse-precourse/java-baseball-6 README, AngularJS Commit Message Conventions(<https://gist.github.com/stephenparish/9941e89d80e2bc58a153>)
- 구현 전에 [docs/README.md](../README.md)에 기능 목록을 체크박스로 씁니다.
- 커밋 하나는 기능 목록 한 항목이며, 그 커밋에서 체크박스를 체크합니다.
- 커밋 메시지는 `<type>(<scope>): <subject>` 형식입니다. type은 feat·fix·docs·style·refactor·test·chore이고, subject는 한국어로 짧게 쓰며 마침표를 붙이지 않습니다. 모든 줄은 100자 이하입니다.
- STEP별 브랜치와 PR을 쓰고, CI 통과와 자체 코드 리뷰 뒤 작업자가 merge commit으로 main에 병합합니다.

## 검토한 대안

- squash 병합: 기능 목록 단위 커밋 이력이 하나로 뭉칩니다.
- 자유 형식 커밋 메시지: 변경 이유와 범위를 찾기 어렵습니다.

## 결과

- 기능 목록의 체크 상태가 곧 진행 상태입니다.
- main에 직접 push하거나 force push하지 않습니다.
