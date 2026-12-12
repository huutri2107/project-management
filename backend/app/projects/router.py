"""Dự án, bản vẽ và tạo dự án từ file Excel.

GET /projects, GET /projects/{id}, DELETE /projects/{id}, GET /drawings.
POST /projects/import/preview: đọc file và trả về những gì sẽ được nạp, không ghi gì.
POST /projects/import/confirm: gửi lại đúng file đó để lưu vào database.
"""

from typing import Any

from fastapi import APIRouter, HTTPException, UploadFile

from app.core.db import DbConnection
from app.projects import service
from app.projects.planliste import Planliste, PlanlisteError, read_planliste
from app.projects.project_import import ProjectExists, check_new_project, delete_project, save_project
from app.projects.schemas import (
    DrawingListItem,
    DrawingOut,
    ImportPreview,
    ImportSummary,
    Project,
    ProjectDetail,
)

router = APIRouter()

# Bằng client_max_body_size của nginx
MAX_FILE_BYTES = 25 * 1024 * 1024


@router.get("/projects", response_model=list[Project], tags=["projects"])
def list_projects(conn: DbConnection) -> list[dict[str, Any]]:
    return service.list_projects(conn)


@router.get("/projects/{project_id}", response_model=ProjectDetail, tags=["projects"])
def get_project(project_id: str, conn: DbConnection) -> dict[str, Any]:
    return service.get_project(conn, project_id)


@router.delete("/projects/{project_id}", status_code=204, tags=["projects"])
def remove_project(project_id: str, conn: DbConnection) -> None:
    delete_project(conn, project_id)


@router.get("/drawings", response_model=list[DrawingListItem], tags=["projects"])
def list_drawings(conn: DbConnection) -> list[dict[str, Any]]:
    """Bản vẽ của mọi dự án, kèm index hiện tại."""
    return service.drawings_with_current_index(conn, None)


def _read_upload(file: UploadFile) -> tuple[bytes, Planliste]:
    content = file.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "The file is too large (maximum 25 MB).")
    try:
        return content, read_planliste(content)
    except PlanlisteError as exc:
        raise HTTPException(422, str(exc)) from None


def _summary(planliste: Planliste) -> dict:
    return {
        "project_id": planliste.project_id,
        "project_name": planliste.project_name,
        "drawing_count": len(planliste.drawings),
        "submission_count": len(planliste.sends),
        "item_count": sum(len(send.items) for send in planliste.sends),
        "skipped_rows": [vars(row) for row in planliste.skipped_rows],
        "warnings": planliste.warnings,
    }


@router.post("/projects/import/preview", tags=["imports"])
def preview_import(file: UploadFile, conn: DbConnection) -> ImportPreview:
    _, planliste = _read_upload(file)
    try:
        check_new_project(conn, planliste.project_id)
    except ProjectExists as exc:
        raise HTTPException(409, str(exc)) from None
    return ImportPreview(
        **_summary(planliste),
        start_date=planliste.start_date,
        recipient=planliste.recipient,
        drawings=[DrawingOut.model_validate(d, from_attributes=True) for d in planliste.drawings],
    )


@router.post("/projects/import/confirm", status_code=201, tags=["imports"])
def confirm_import(file: UploadFile, conn: DbConnection) -> ImportSummary:
    content, planliste = _read_upload(file)
    try:
        save_project(conn, planliste, content)
    except ProjectExists as exc:
        raise HTTPException(409, str(exc)) from None
    return ImportSummary(**_summary(planliste))
