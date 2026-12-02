#!/bin/sh
# 읽기 전용 계정(anyseats_reader) 비밀번호를 환경 변수 READONLY_DB_PASSWORD로 설정한다.
# 값이 없으면 비밀번호 없이 두어 로그인할 수 없게 한다.
set -eu

if [ -n "${READONLY_DB_PASSWORD:-}" ]; then
  printf '%s\n' "ALTER ROLE anyseats_reader PASSWORD :'reader_password';" \
    | psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
        -v reader_password="$READONLY_DB_PASSWORD"
fi
