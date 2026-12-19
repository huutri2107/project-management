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
from contextvars import ContextVar
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import Depends, HTTPException
from psycopg import sql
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


def connect(*, accounts: bool = False, **kwargs: Any) -> Connection:
    settings = get_settings()
    url = (settings.accounts_database_url if accounts else settings.database_url).get_secret_value()
    if not url:
        raise DatabaseUnavailable("Database URL is not set")
    try:
        return psycopg.connect(
            url, connect_timeout=CONNECT_TIMEOUT_SECONDS, row_factory=dict_row, **kwargs
        )
    except psycopg.Error as exc:
        raise DatabaseUnavailable(type(exc).__name__) from None


# Only the authenticated owner uses the original database and files. A missing
# dependency must never silently open that workspace for an API request.
workspace: ContextVar[UUID | Literal["public"]] = ContextVar("workspace")


def member_schema(user_id: UUID) -> str:
    return "pm_user_" + user_id.hex


def member_dir(user_id: UUID) -> Path:
    return get_settings().data_dir / "workspaces" / member_schema(user_id)


def workspace_dir() -> Path:
    owner = workspace.get()
    return get_settings().data_dir if owner == "public" else member_dir(owner)


def get_db() -> Iterator[Connection]:
    owner = workspace.get()
    with connect(accounts=owner != "public") as conn:
        if owner != "public":
            # Do not let deletion race an upload or export in this workspace.
            if not conn.execute(
                "SELECT 1 FROM pm_auth.users WHERE user_id=%s AND active AND NOT is_admin FOR SHARE",
                (owner,),
            ).fetchone():
                raise HTTPException(401, "Please sign in again.")
            conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(member_schema(owner))))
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
