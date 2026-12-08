-- 자리있니 스키마(ADR 0016).
-- 시각 판단은 서버 공통 시계가 하므로 now() 기본값을 두지 않고 값을 인자로 받는다(ADR 0007).

-- 운영 시간, 좌석 정책 수치, 시연 시계 오프셋. 행은 하나만 둔다(ADR 0003).
-- 시각 계산은 Asia/Seoul 기준이며 시간대는 서버 코드(app/clock.py)에 고정한다.
CREATE TABLE library_settings (
    id                     smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    regular_open           time     NOT NULL DEFAULT '07:00',
    regular_close          time     NOT NULL DEFAULT '22:00',
    usage_duration         interval NOT NULL DEFAULT '4 hours',
    checkin_deadline_after interval NOT NULL DEFAULT '20 minutes',
    checkin_reminder_after interval NOT NULL DEFAULT '10 minutes',
    end_reminder_before    interval NOT NULL DEFAULT '30 minutes',
    extension_window       interval NOT NULL DEFAULT '1 hour',
    extension_length       interval NOT NULL DEFAULT '2 hours',
    max_extensions         smallint NOT NULL DEFAULT 2 CHECK (max_extensions >= 0),
    demo_clock_offset      interval NOT NULL DEFAULT '0',
    CHECK (regular_open < regular_close),
    CHECK (regular_close < '24:00'),
    CHECK (checkin_reminder_after < checkin_deadline_after)
);

-- 학번·이름 간이 식별(ADR 0014). 시연에는 가상 학번만 쓴다.
CREATE TABLE members (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_no text        NOT NULL UNIQUE CHECK (student_no ~ '^[0-9]{10}$'),
    name       text        NOT NULL CHECK (char_length(btrim(name)) BETWEEN 1 AND 30),
    created_at timestamptz NOT NULL
);

-- 학교 앱 1층 좌석 배치도의 좌석(ADR 0039). 번호는 학교 앱과 같고, pos_x·pos_y는 배치도의 좌석 중심(px)이다.
CREATE TABLE seats (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seat_no       text     NOT NULL UNIQUE CHECK (seat_no ~ '^[1-9][0-9]*$'),
    pos_x         smallint NOT NULL CHECK (pos_x >= 0),
    pos_y         smallint NOT NULL CHECK (pos_y >= 0),
    is_window     boolean  NOT NULL DEFAULT false,
    has_outlet    boolean  NOT NULL DEFAULT false,
    has_partition boolean  NOT NULL DEFAULT false,
    enabled       boolean  NOT NULL DEFAULT true,
    UNIQUE (pos_x, pos_y)
);

-- 학교 시스템에서 읽은 좌석 현황과 갱신 시각(ADR 0005).
CREATE TABLE seat_status (
    seat_id     integer PRIMARY KEY REFERENCES seats (id) ON DELETE CASCADE,
    occupied    boolean     NOT NULL,
    observed_at timestamptz NOT NULL
);

-- 학생이 '배정 완료'로 알려 준 이용 기록(ADR 0006).
CREATE TABLE usages (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_id        bigint      NOT NULL REFERENCES members (id),
    seat_id          integer     NOT NULL REFERENCES seats (id),
    status           text        NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'ENDED')),
    started_at       timestamptz NOT NULL,
    ends_at          timestamptz NOT NULL,
    checkin_deadline timestamptz NOT NULL,
    extension_count  smallint    NOT NULL DEFAULT 0 CHECK (extension_count >= 0),
    ended_at         timestamptz,
    end_reason       text        CHECK (end_reason IN ('RETURNED', 'EXPIRED', 'CLOSED')),
    created_at       timestamptz NOT NULL,
    updated_at       timestamptz NOT NULL,
    CHECK (started_at < ends_at),
    CHECK (
        (status = 'ACTIVE' AND ended_at IS NULL AND end_reason IS NULL)
        OR (status = 'ENDED' AND ended_at IS NOT NULL AND end_reason IS NOT NULL)
    )
);

-- 회원별 활성 이용 1건. 동시 요청도 데이터베이스가 마지막으로 막는다.
CREATE UNIQUE INDEX usages_one_active_per_member ON usages (member_id) WHERE status = 'ACTIVE';
-- 좌석별 활성 이용 1건. 다른 학생이 이미 '배정 완료'한 좌석은 거절한다(ADR 0034).
CREATE UNIQUE INDEX usages_one_active_per_seat ON usages (seat_id) WHERE status = 'ACTIVE';
CREATE INDEX usages_active_ends_at ON usages (ends_at) WHERE status = 'ACTIVE';

-- 앱 안 알림(ADR 0009). reference_at은 예고가 가리키는 기준 시각이고,
-- event_key UNIQUE가 정리 작업을 여러 번 돌려도 알림이 한 번만 생기게 한다.
CREATE TABLE notifications (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_id    bigint      NOT NULL REFERENCES members (id),
    usage_id     bigint      REFERENCES usages (id),
    kind         text        NOT NULL CHECK (kind IN (
                     'usage_started', 'checkin_reminder', 'end_reminder',
                     'usage_extended', 'usage_ended'
                 )),
    title        text        NOT NULL,
    body         text        NOT NULL,
    reference_at timestamptz,
    event_key    text        NOT NULL UNIQUE,
    created_at   timestamptz NOT NULL,
    read_at      timestamptz
);

CREATE INDEX notifications_member_recent ON notifications (member_id, id DESC);

-- 시험기간 [시작, 종료). 기간끼리 겹치지 않는다(ADR 0004).
CREATE TABLE exam_periods (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_at  timestamptz NOT NULL,
    ends_at    timestamptz NOT NULL,
    note       text,
    created_at timestamptz NOT NULL,
    CHECK (starts_at < ends_at),
    CONSTRAINT exam_periods_no_overlap
        EXCLUDE USING gist (tstzrange(starts_at, ends_at, '[)') WITH &&)
);
