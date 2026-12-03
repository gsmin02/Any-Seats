# 0022. 백엔드 개발 도구

- 상태: 채택됨
- 날짜: 2026-12-02
- 출처: STEP 1 작업자 결정. [0021](0021-runtime-compose.md)이 패키지 도구 같은 세부를 작업자에게 맡겼습니다.

## 맥락

백엔드는 Python 3.12 + FastAPI로 정해졌습니다([0021](0021-runtime-compose.md)). 의존성 고정, 코드 검사, 데이터베이스 접근, 테스트 실행 방식은 정해지지 않았습니다. 테스트는 실제 PostgreSQL로 해야 합니다([0018](0018-test-ci-strategy.md)).

## 결정

| 구분 | 선택 |
| --- | --- |
| 의존성·가상환경 | uv. `backend/pyproject.toml`과 `uv.lock`을 커밋하고, 앱은 패키지로 배포하지 않습니다(`package = false`). |
| 코드 검사 | ruff(`ruff check`, `ruff format`), 한 줄 100자 |
| 데이터베이스 접근 | ORM 없이 psycopg 3 동기 API와 `psycopg_pool.ConnectionPool`로 SQL을 직접 씁니다. FastAPI의 동기 경로 함수는 스레드 풀에서 돕니다. |
| 서버 실행 | `uvicorn app.main:create_app --factory`. 설정과 시계를 주입해 테스트에서도 같은 팩토리를 씁니다. |
| 테스트 | pytest와 FastAPI `TestClient`. 테스트 세션마다 `TEST_DATABASE_URL`의 서버에 임시 데이터베이스를 만들고 `db/init/*.sql`을 차례로 적용한 뒤 지웁니다. |

Starlette `TestClient`는 httpx 대신 httpx2를 권하는 폐기 예정 경고를 냅니다. 검증된 httpx를 계속 쓰고, 이 경고는 pytest 설정에서만 숨깁니다.

## 검토한 대안

- pip + requirements.txt: 잠금 파일이 없어 CI와 로컬의 버전이 어긋날 수 있습니다.
- Poetry: 쓸 수 있지만 uv가 설치와 잠금이 더 빠르고 Python 버전 관리까지 맡습니다.
- black + flake8 + isort: ruff 하나로 같은 검사를 합니다.
- SQLAlchemy ORM: 부분 UNIQUE·EXCLUDE 같은 제약을 SQL로 직접 쓰기로 했으므로([0016](0016-data-model.md)) 얻는 것이 적습니다.
- asyncpg·psycopg 비동기 API: 걷는 뼈대 규모에서는 동기 코드가 읽기 쉽고, 동시 요청은 스레드 풀과 연결 풀로 충분합니다.

## 결과

- 로컬에서 테스트하려면 PostgreSQL이 떠 있어야 하고 `TEST_DATABASE_URL`을 맞춰야 합니다.
- 연결 풀 최대 10개와 스레드 풀 크기가 동시 처리 한도입니다. 부하가 커지면 다시 검토합니다.
- httpx2가 정착하면 테스트 의존성을 바꾸고 경고 숨김 설정을 지웁니다.
