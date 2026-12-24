"""Dự án, bản vẽ và tạo dự án từ file Excel.

GET /projects, GET /projects/{id}, DELETE /projects/{id}, GET /drawings.
POST /projects/import/preview: đọc file và trả về những gì sẽ được nạp, không ghi gì.
POST /projects/import/confirm: gửi lại đúng file đó để lưu vào database.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Form, HTTPException, Path, Query, UploadFile
from pydantic import TypeAdapter, ValidationError

from app.core.db import DbConnection, DbId
from app.core.accounts import SignedIn
from app.core.teams_chat import cleanup_chat, project_key
from app.projects import service
from app.projects.drawing_update import update_register
from app.projects.planliste import Planliste, PlanlisteError, read_planliste
from app.projects.project_import import ProjectExists, check_new_project, delete_project, save_project
from app.projects.template_sources import remember_sources, store_original
from app.projects.schemas import (
    Drawing as DrawingModel,
    DrawingCreate,
    DrawingListItem,
    DrawingMove,
    DrawingOut,
    DrawingUpdate,
    EstimatedPlanliste,
    ImportPreview,
    ImportSummary,
    Project,
    ProjectDetail,
    ProjectSection,
    SectionCreate,
    SectionUpdate,
)

router = APIRouter()

# Bằng client_max_body_size của nginx
MAX_FILE_BYTES = 25 * 1024 * 1024


@router.get("/projects", response_model=list[Project], tags=["projects"])
def list_projects(conn: DbConnection) -> list[dict[str, Any]]:
    return service.list_projects(conn)


@router.get("/projects/{project_id}", response_model=ProjectDetail, tags=["projects"])
def get_project(
    project_id: str,
    conn: DbConnection,
    before_submission_id: int | None = Query(default=None, ge=1),
) -> dict[str, Any]:
    return service.get_project(conn, project_id, before_submission_id)


@router.post("/projects/{project_id}/estimated-planliste", status_code=201, tags=["projects"])
def set_estimate(project_id: str, data: EstimatedPlanliste, conn: DbConnection) -> EstimatedPlanliste:
    service.set_estimated_count(conn, project_id, data.drawing_count)
    return data


@router.delete("/projects/{project_id}", status_code=204, tags=["projects"])
def remove_project(project_id: str, conn: DbConnection, user: SignedIn) -> None:
    key = project_key(conn, user.user_id, project_id)
    delete_project(conn, project_id)
    cleanup_chat(key)


@router.get("/drawings", response_model=list[DrawingListItem], tags=["projects"])
def list_drawings(conn: DbConnection) -> list[dict[str, Any]]:
    """Bản vẽ của mọi dự án, kèm index hiện tại."""
    return service.drawings_with_current_index(conn, None)


@router.post("/projects/{project_id}/drawings", response_model=DrawingModel, status_code=201, tags=["projects"])
def create_drawing(project_id: str, data: DrawingCreate, conn: DbConnection) -> dict[str, Any]:
    return service.create_drawing(conn, project_id, data)


@router.patch("/drawings/{drawing_id}", response_model=DrawingModel, tags=["projects"])
def update_drawing(
    drawing_id: Annotated[DbId, Path()], data: DrawingUpdate, conn: DbConnection
) -> dict[str, Any]:
    return service.update_drawing(conn, drawing_id, data)


@router.patch("/drawings/{drawing_id}/move", status_code=204, tags=["projects"])
def move_drawing(
    drawing_id: Annotated[DbId, Path()], data: DrawingMove, conn: DbConnection
) -> None:
    service.move_drawing(conn, drawing_id, data.direction)


@router.delete("/drawings/{drawing_id}", status_code=204, tags=["projects"])
def delete_drawing(drawing_id: Annotated[DbId, Path()], conn: DbConnection) -> None:
    service.delete_drawing(conn, drawing_id)


@router.post(
    "/projects/{project_id}/sections",
    response_model=ProjectSection,
    status_code=201,
    tags=["projects"],
)
def create_section(project_id: str, data: SectionCreate, conn: DbConnection) -> dict[str, Any]:
    """Thêm dòng tiêu đề nhóm, mặc định ở cuối sheet."""
    return service.create_section(conn, project_id, data)


@router.patch("/sections/{section_id}", response_model=ProjectSection, tags=["projects"])
def update_section(
    section_id: Annotated[DbId, Path()], data: SectionUpdate, conn: DbConnection
) -> dict[str, Any]:
    return service.update_section(conn, section_id, data)


@router.delete("/sections/{section_id}", status_code=204, tags=["projects"])
def delete_section(section_id: Annotated[DbId, Path()], conn: DbConnection) -> None:
    service.delete_section(conn, section_id)


def _file_bytes(file: UploadFile) -> bytes:
    content = file.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "The file is too large (maximum 25 MB).")
    return content


@router.post("/projects/{project_id}/drawing-update/preview", tags=["projects"])
def preview_update(project_id: str, file: UploadFile, conn: DbConnection):
    return update_register(conn, project_id, _file_bytes(file))


@router.post("/projects/{project_id}/drawing-update/confirm", tags=["projects"])
def confirm_update(project_id: str, file: UploadFile, conn: DbConnection,
                   version: Annotated[str, Form()], matches: Annotated[str, Form()],
                   accept: Annotated[bool, Form()] = False,
                   remove: Annotated[str, Form()] = "[]"):
    try:
        choices = TypeAdapter(dict[int, int | None]).validate_json(matches)
        removed = TypeAdapter(set[int]).validate_json(remove)
    except ValidationError:
        raise HTTPException(422, "Invalid drawing matches.") from None
    return update_register(conn, project_id, _file_bytes(file), version, choices, accept, removed)


def _read_upload(file: UploadFile) -> tuple[bytes, Planliste]:
    content = _file_bytes(file)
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


@router.post("/projects/{project_id}/restore-planliste", status_code=204, tags=["projects"])
def restore_planliste(project_id: str, file: UploadFile, conn: DbConnection) -> None:
    """Attach only the missing original. Never import drawings or submissions again."""
    service.require_project(conn, project_id)
    content, planliste = _read_upload(file)
    if planliste.project_id != project_id:
        raise HTTPException(422, f"Select the original Planliste for {project_id}. Check cell B2.")
    if remember_sources(conn, project_id, before_edit=True):
        raise HTTPException(409, "This project already has its original Planliste.")
    store_original(conn, project_id, content)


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
