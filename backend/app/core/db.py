"""Kết nối Postgres.

Trong endpoint:

    from app.core.db import DbConnection

    @router.get("/...")
    def handler(conn: DbConnection):
        rows = conn.execute("SELECT ... WHERE drawing_id = %s", (drawing_id,)).fetchall()

Mỗi request là một transaction: commit khi endpoint chạy xong, rollback khi có lỗi.
Mỗi dòng trả về là một dict.
"""

import logging
from collections.abc import Iterator
from typing import Annotated, Any

import psycopg
from fastapi import Depends
from psycopg.rows import DictRow, dict_row
from pydantic import Field

from app.core.config import get_settings

logger = logging.getLogger("uvicorn.error")

CONNECT_TIMEOUT_SECONDS = 5

Connection = psycopg.Connection[DictRow]

# Các cột id là bigint: số lớn hơn sẽ làm database báo lỗi
DbId = Annotated[int, Field(ge=1, le=2**63 - 1)]


class DatabaseUnavailable(Exception):
    """Không mở được kết nối.

    Thông báo chỉ chứa tên lỗi: lỗi gốc của libpq có thể chứa cả chuỗi kết nối
    (kèm mật khẩu) nên không được log hay trả về client.
    """


def connect(**kwargs: Any) -> Connection:
    url = get_settings().database_url.get_secret_value()
    if not url:
        raise DatabaseUnavailable("DATABASE_URL is not set")
    try:
        return psycopg.connect(
            url, connect_timeout=CONNECT_TIMEOUT_SECONDS, row_factory=dict_row, **kwargs
        )
    except psycopg.Error as exc:
        raise DatabaseUnavailable(type(exc).__name__) from None


def get_db() -> Iterator[Connection]:
    with connect() as conn:
        yield conn


# scope="function": commit trước khi trả response, để client không nhận "thành công" khi commit lỗi
DbConnection = Annotated[Connection, Depends(get_db, scope="function")]


def check_database() -> bool:
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
    except (DatabaseUnavailable, psycopg.Error) as exc:
        reason = exc if isinstance(exc, DatabaseUnavailable) else type(exc).__name__
        logger.warning("Database check failed: %s", reason)
        return False
    return True
