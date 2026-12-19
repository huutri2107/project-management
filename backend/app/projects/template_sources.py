"""Local identity map for the original Planliste, independent of mutable sort order."""

import hashlib
import json
import re
from pathlib import Path

from app.core.db import Connection, workspace_dir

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


def remember_sources(conn: Connection, project_id: str) -> None:
    """Snapshot the original keys once under the project lock, before the first edit."""
    template = template_file(project_id)
    path = template.with_suffix(".sources.json")
    if path.exists() or not template.is_file():
        return
    sources = {}
    for table, key, field in (("drawings", "drawing_id", "drawing_code"),
                              ("drawing_sections", "section_id", "name")):
        rows = conn.execute(
            f"SELECT {key}, {field} FROM {table} WHERE project_id = %s", (project_id,)
        ).fetchall()
        sources[key] = {str(row[key]): row[field] for row in rows}
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(sources), encoding="utf-8")
    temp.replace(path)


def attach_sources(template: Path, sections: list[dict], drawings: list[dict]) -> None:
    """Attach original rows by snapshot ID, falling back to the stable name/code."""
    path = template.with_suffix(".sources.json")
    sources = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    for records, key, field, dest in (
        (sections, "section_id", "name", "template_name"),
        (drawings, "drawing_id", "drawing_code", "template_code"),
    ):
        for item in records:
            # IDs can change when a project is recreated while its original
            # workbook and source snapshot remain on disk. Fall back to the
            # stable section name / drawing code so the exporter can still
            # reuse the original row styles and formulas.
            item[dest] = item[field] if sources is None else sources[key].get(str(item[key]), item[field])
