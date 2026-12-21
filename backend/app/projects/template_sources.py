"""Keep the original Planliste and its row identities independent of sheet edits."""

import hashlib
import json
import re
from pathlib import Path

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from app.core.db import Connection, workspace_dir
from app.projects.planliste import PlanlisteError, read_planliste

TEMPLATE_DIR = "templates"


def template_file(project_id: str) -> Path:
    """File gốc của dự án: phần đọc được chỉ gồm ký tự an toàn, thêm mã băm để hai ID không trùng file.

    Luôn mang đuôi .xlsm, kể cả khi tải lên .xlsx: openpyxl và LibreOffice nhận dạng theo nội dung.
    """
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", project_id)[:80]
    digest = hashlib.sha256(project_id.encode()).hexdigest()[:8]
    return workspace_dir() / TEMPLATE_DIR / f"{safe_id}_{digest}.xlsm"


def estimate_file(project_id: str) -> Path:
    return template_file(project_id).with_suffix(".estimate.txt")


def estimated_count(project_id: str) -> int | None:
    try:
        return int(estimate_file(project_id).read_text(encoding="ascii"))
    except FileNotFoundError:
        return None


def _snapshot(conn: Connection, project_id: str) -> dict:
    sources = {}
    for table, key, field in (("drawings", "drawing_id", "drawing_code"),
                              ("drawing_sections", "section_id", "name")):
        rows = conn.execute(
            f"SELECT {key}, {field} FROM {table} WHERE project_id = %s", (project_id,)
        ).fetchall()
        sources[key] = {str(row[key]): row[field] for row in rows}
    return sources


def store_original(conn: Connection, project_id: str, content: bytes | None, sources: dict | None = None) -> None:
    """Attach once. A project edited before restoration may already have its row map."""
    result = conn.execute(
        """INSERT INTO project_planlistes (project_id, original, sources) VALUES (%s, %s, %s)
           ON CONFLICT (project_id) DO UPDATE SET original = EXCLUDED.original
           WHERE project_planlistes.original IS NULL AND EXCLUDED.original IS NOT NULL""",
        (project_id, content, Jsonb(sources or _snapshot(conn, project_id))),
    )
    if not result.rowcount and content is not None:
        raise HTTPException(409, "This project already has its original Planliste.")


def remember_sources(conn: Connection, project_id: str, *, before_edit: bool = False) -> bool:
    """Adopt a legacy file once. Snapshot even a missing template's row keys before edits."""
    query = "SELECT original IS NOT NULL AS present FROM project_planlistes WHERE project_id = %s"
    saved = conn.execute(query, (project_id,)).fetchone()
    if saved is not None:
        return saved["present"]
    path = template_file(project_id)
    if not before_edit and not path.is_file():
        return False
    if not conn.execute("SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE", (project_id,)).fetchone():
        raise HTTPException(404, "Project not found.")
    # A concurrent import, restore or first edit may have finished while we waited.
    saved = conn.execute(query, (project_id,)).fetchone()
    if saved is not None:
        return saved["present"]
    content = None
    if path.is_file():
        try:
            data = path.read_bytes()
            if read_planliste(data).project_id == project_id:
                content = data
        except (OSError, PlanlisteError):
            pass
    if not before_edit and content is None:
        return False
    snapshot = path.with_suffix(".sources.json")
    sources = json.loads(snapshot.read_text(encoding="utf-8")) if snapshot.is_file() else None
    store_original(conn, project_id, content, sources)
    return content is not None


def load_original(conn: Connection, project_id: str) -> tuple[bytes, dict]:
    query = "SELECT original, sources FROM project_planlistes WHERE project_id = %s"
    row = conn.execute(query, (project_id,)).fetchone()
    if row is None and remember_sources(conn, project_id):
        row = conn.execute(query, (project_id,)).fetchone()
    if not row or row["original"] is None:
        raise HTTPException(409, f"Open Edit Planliste for {project_id} and restore the original Excel file.")
    return bytes(row["original"]), row["sources"]


def attach_sources(sources: dict, sections: list[dict], drawings: list[dict]) -> None:
    for records, key, dest in (
        (sections, "section_id", "template_name"),
        (drawings, "drawing_id", "template_code"),
    ):
        for item in records:
            # A newly created drawing must not inherit private notes from a reused code.
            item[dest] = sources[key].get(str(item[key]))
