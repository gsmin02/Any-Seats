-- 기본 설정 한 행과 시연 좌석 시드.

INSERT INTO library_settings DEFAULT VALUES;

-- 시연용 가상 배치 80석(실제 열람실 배치가 아니다). 좌석 번호는 존 안에서 행 우선으로 매긴다.
--   A존 4행 x 7열: 1행 창가, 양 끝 열 콘센트
--   B존 4행 x 7열: 전 좌석 칸막이, 양 끝 열 콘센트
--   C존 4행 x 6열: 1행 창가, 전 좌석 콘센트(노트북석)
INSERT INTO seats (seat_no, zone, row_no, col_no, is_window, has_outlet, has_partition)
SELECT
    format('%s-%s', z.zone, lpad(((r - 1) * z.cols + c)::text, 2, '0')),
    z.zone,
    r,
    c,
    z.zone IN ('A', 'C') AND r = 1,
    z.zone = 'C' OR c IN (1, z.cols),
    z.zone = 'B'
FROM (VALUES ('A', 4, 7), ('B', 4, 7), ('C', 4, 6)) AS z (zone, rows, cols)
CROSS JOIN LATERAL generate_series(1, z.rows) AS r
CROSS JOIN LATERAL generate_series(1, z.cols) AS c
ORDER BY z.zone, r, c;
