"""챗봇에 노출하는 읽기 전용 조회."""

from datetime import datetime

from psycopg_pool import ConnectionPool

from app.api.opening_hours import OpeningHoursResponse, get_opening_hours
from app.api.seats import AvailableSeatsResponse, get_available_seats


class LibraryQueries:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def operating_hours(self, now: datetime) -> OpeningHoursResponse:
        return get_opening_hours(now, self.pool)

    def available_seats(
        self,
        now: datetime,
        *,
        window: bool | None = None,
        outlet: bool | None = None,
        partition: bool | None = None,
    ) -> AvailableSeatsResponse:
        return get_available_seats(now, self.pool, window, outlet, partition)

    def my_usage(self, student_no: str, now: datetime) -> dict | None:
        with self.pool.connection() as conn:
            return conn.execute(
                """
                SELECT seat_no, ends_at, checkin_deadline, extension_count
                FROM v_member_usage
                WHERE student_no = %s AND status = 'ACTIVE' AND ends_at > %s
                """,
                (student_no, now),
            ).fetchone()
