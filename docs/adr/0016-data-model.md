# 0016. 데이터 모델과 초기화 SQL

- 상태: 채택됨. `seats`의 존·행·열은 [0039](0039-real-seat-map.md)에서 배치도 좌표로, 볼륨 초기화 방법은 DB 볼륨만 지우도록 개정
- 날짜: 2026-12-02
- 출처: D17(데이터). 소유자 지시로 권장안을 적용했습니다.

## 맥락

1인 1기록, 시험기간 겹침 금지, 알림 중복 방지 같은 규칙은 동시 요청에서도 지켜져야 합니다. 시연 환경은 노트북에서 `docker compose up`으로 처음부터 만들 수 있어야 합니다.

## 결정

- 테이블: Member, Seat, SeatStatus, Usage, Notification, ExamPeriod, LibrarySettings.
- LibrarySettings에는 운영 시간, 정책 수치, 시연 시계 오프셋을 둡니다.
- 스키마는 PostgreSQL 초기화 SQL(docker-entrypoint-initdb.d)로 만듭니다. 스키마가 바뀌면 시연 DB 볼륨을 초기화합니다.
- 시험기간 겹침은 EXCLUDE(tstzrange) 제약으로 막습니다.
- 회원별 활성 이용 1건은 부분 UNIQUE 인덱스, 알림 중복은 event_key UNIQUE로 막습니다.

## 검토한 대안

- 마이그레이션 도구(Alembic 등): 시연 DB를 매번 새로 만드는 지금 규모에서는 관리 부담이 더 큽니다.
- ORM으로 스키마 생성: EXCLUDE·부분 UNIQUE 같은 PostgreSQL 제약을 SQL로 직접 쓰는 편이 분명합니다.

## 결과

- 스키마를 바꾸면 `docker compose down -v`로 볼륨을 지워야 합니다. 운영 데이터를 보존하는 마이그레이션은 범위 밖입니다.
- 테스트도 같은 초기화 SQL로 데이터베이스를 만듭니다.
