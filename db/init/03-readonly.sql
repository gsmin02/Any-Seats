-- STEP 2 조회 도구용 읽기 전용 계정(ADR 0011). 필요한 뷰만 SELECT할 수 있다.
-- 비밀번호는 04-readonly-password.sh가 READONLY_DB_PASSWORD로 설정한다. 설정 전에는 로그인할 수 없다.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'anyseats_reader') THEN
        CREATE ROLE anyseats_reader LOGIN;
    END IF;
END
$$;

-- 좌석 속성과 마지막으로 읽은 현황
CREATE VIEW v_seat_availability AS
SELECT s.seat_no, s.zone, s.row_no, s.col_no,
       s.is_window, s.has_outlet, s.has_partition, s.enabled,
       st.occupied, st.observed_at
FROM seats s
LEFT JOIN seat_status st ON st.seat_id = s.id;

-- 학번별 이용 기록(이름은 내보내지 않는다)
CREATE VIEW v_member_usage AS
SELECT m.student_no, u.id AS usage_id, s.seat_no, u.status,
       u.started_at, u.ends_at, u.checkin_deadline, u.extension_count,
       u.ended_at, u.end_reason
FROM usages u
JOIN members m ON m.id = u.member_id
JOIN seats s ON s.id = u.seat_id;

-- 운영 시간·정책 수치·시연 시계 오프셋
CREATE VIEW v_library_settings AS
SELECT timezone, regular_open, regular_close, usage_duration,
       checkin_deadline_after, checkin_reminder_after, end_reminder_before,
       extension_window, extension_length, max_extensions, demo_clock_offset
FROM library_settings;

CREATE VIEW v_exam_periods AS
SELECT id, starts_at, ends_at, note
FROM exam_periods;

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO anyseats_reader', current_database());
END
$$;
GRANT USAGE ON SCHEMA public TO anyseats_reader;
GRANT SELECT ON v_seat_availability, v_member_usage, v_library_settings, v_exam_periods
    TO anyseats_reader;
