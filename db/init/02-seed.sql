-- 기본 설정 한 행과 시연 좌석 시드.

INSERT INTO library_settings DEFAULT VALUES;

-- 1층 아이리스 플랫폼 러닝랩의 공식 좌석 수 122석(ADR 0037). 존 구분과 좌석 속성은 현장 실사 전의
-- 시연용 가상 배치다. 좌석 번호는 존 안에서 행 우선으로 매기고, 마지막 행은 남은 좌석만 채운다.
--   A존 42석, 7열 x 6행: 1행 창가, 양 끝 열 콘센트
--   B존 40석, 7열 x 6행(마지막 행 5석): 전 좌석 칸막이, 양 끝 열 콘센트
--   C존 40석, 6열 x 7행(마지막 행 4석): 1행 창가, 전 좌석 콘센트(노트북석)
INSERT INTO seats (seat_no, zone, row_no, col_no, is_window, has_outlet, has_partition)
SELECT
    format('%s-%s', z.zone, lpad(n::text, 2, '0')),
    z.zone,
    (n - 1) / z.cols + 1,
    (n - 1) % z.cols + 1,
    z.zone IN ('A', 'C') AND (n - 1) / z.cols = 0,
    z.zone = 'C' OR (n - 1) % z.cols + 1 IN (1, z.cols),
    z.zone = 'B'
FROM (VALUES ('A', 42, 7), ('B', 40, 7), ('C', 40, 6)) AS z (zone, seats, cols)
CROSS JOIN LATERAL generate_series(1, z.seats) AS n
ORDER BY z.zone, n;
