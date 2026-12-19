"""Chạy migration khi backend khởi động.

Đặt file `NNN_ten.sql` (ví dụ `001_schema.sql`) vào `backend/migrations/`.
File chạy theo thứ tự tên, mỗi file trong một transaction và chỉ chạy một lần
(đã chạy thì ghi vào bảng `schema_migrations`). Không viết BEGIN/COMMIT trong file.
Khi chưa có file nào thì không kết nối tới database.
"""

import logging
from pathlib import Path

from psycopg import sql

from app.core.config import get_settings
from app.core.db import Connection, connect

logger = logging.getLogger("uvicorn.error")

# Khoá để hai backend khởi động cùng lúc không chạy trùng migration
ADVISORY_LOCK_ID = 2026121201


def migrate_schema(conn: Connection, schema: str, files: list[Path]) -> list[str]:
    """The search path never falls back to another workspace, even on first setup."""
    select_schema = sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(schema))
    with conn.transaction():
        conn.execute(select_schema)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " name text PRIMARY KEY,"
            " applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row["name"] for row in conn.execute("SELECT name FROM schema_migrations")}
    applied = []
    for file in files:
        if file.name in done:
            continue
        with conn.transaction():
            conn.execute(select_schema)
            conn.execute(file.read_text(encoding="utf-8-sig"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (file.name,))
        applied.append(file.name)
    return applied


def run_migrations(migrations_dir: Path | None = None) -> list[str]:
    """Trả về tên các file vừa chạy. Migration lỗi thì ném exception, backend không khởi động."""
    directory = migrations_dir or get_settings().migrations_dir
    files = sorted(directory.glob("*.sql"))
    if not files:
        return []

    with connect(autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_ID,))
        try:
            applied_now = migrate_schema(conn, "public", files)
            for name in applied_now:
                logger.info("Applied migration %s", name)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_ID,))
    return applied_now
