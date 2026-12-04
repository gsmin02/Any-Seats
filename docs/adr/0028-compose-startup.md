# 0028. Compose 기동과 API 프록시

- 상태: 채택됨
- 날짜: 2026-12-04

## 맥락

개발 환경에서 한 명령으로 네 서비스를 실행하고, Nginx를 통해 화면과 API에 같은 주소로 접속합니다. PostgreSQL 초기화 SQL이 끝난 뒤 서버가 연결되어야 합니다.

## 결정

PostgreSQL TCP 준비 상태와 FastAPI의 `/health`를 Compose `service_healthy` 조건으로 검사합니다. Nginx는 `/api` 접두어를 제거하고 Docker 내부 DNS로 서버를 찾습니다. Node 빌드에서는 `npm ci`, 백엔드 이미지에서는 개발 의존성을 제외한 `uv sync --frozen`을 실행합니다. 호스트에는 웹 포트만 로컬 주소로 엽니다.

- [Docker Compose 기동 순서](https://docs.docker.com/compose/how-tos/startup-order/)
- [uv Docker 통합 가이드](https://docs.astral.sh/uv/guides/integration/docker/)

## 검토한 대안

별도 대기 스크립트와 호스트 API 포트도 가능하지만, Compose 준비 상태 검사와 같은 출처의 Nginx 프록시로 충분합니다.

## 결과

브라우저는 웹 포트 하나로 화면과 API를 사용합니다. 모델은 Ollama 볼륨에 저장하고 처음 사용할 때 받습니다. 좌석 안내 화면의 기동은 모델 다운로드에 의존하지 않습니다.
