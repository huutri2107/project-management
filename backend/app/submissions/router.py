"""Các lần gửi và xem trước index (task 04): /submissions, /projects/{id}/submissions, /projects/{id}/drawings/next-index."""

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query

from app.core.db import DbConnection, DbId
from app.projects import drawings_with_current_index, require_project
from app.submissions import service
from app.submissions.revision import IndexMode
from app.submissions.schemas import (
    NextIndexPreview,
    Submission,
    SubmissionCreate,
    SubmissionDateUpdate,
    SubmissionDetail,
    SubmissionDurationUpdate,
    SubmissionItem,
    SubmissionItemUpdate,
    SubmissionUpdate,
    Team,
    TeamCreate,
)

router = APIRouter(tags=["submissions"])


@router.get("/teams", response_model=list[Team])
def list_teams(conn: DbConnection) -> list[dict[str, Any]]:
    return service.list_teams(conn)


@router.post("/teams", response_model=Team, status_code=201)
def create_team(data: TeamCreate, conn: DbConnection) -> dict[str, Any]:
    return service.create_team(conn, data)


@router.get("/submissions", response_model=list[Submission])
def list_all_submissions(
    conn: DbConnection,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    # Lặp lại tham số để lọc nhiều dự án: ?project_id=A&project_id=B
    project_id: Annotated[list[str] | None, Query()] = None,
) -> list[dict[str, Any]]:
    """Timeline chung cho mọi dự án; `from` và `to` tính cả hai đầu."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "'from' must be on or before 'to'.")
    return service.list_submissions(conn, project_id, date_from, date_to)


@router.get("/submissions/{submission_id}", response_model=SubmissionDetail)
def get_submission(submission_id: Annotated[DbId, Path()], conn: DbConnection) -> dict[str, Any]:
    return service.get_submission(conn, submission_id)


@router.patch("/submissions/{submission_id}/duration", response_model=Submission)
def update_submission_duration(
    submission_id: Annotated[DbId, Path()],
    data: SubmissionDurationUpdate,
    conn: DbConnection,
) -> dict[str, Any]:
    return service.update_submission_duration(
        conn, submission_id, data.duration_days, data.anchor
    )


@router.patch("/submissions/{submission_id}/date", response_model=Submission)
def update_submission_date(
    submission_id: Annotated[DbId, Path()], data: SubmissionDateUpdate, conn: DbConnection
) -> dict[str, Any]:
    return service.update_submission_date(conn, submission_id, data.submission_date)


@router.patch("/submissions/{submission_id}", response_model=SubmissionDetail)
def update_submission(
    submission_id: Annotated[DbId, Path()], data: SubmissionUpdate, conn: DbConnection
) -> dict[str, Any]:
    return service.update_submission(conn, submission_id, data)


@router.delete("/submissions/{submission_id}", status_code=204)
def delete_submission(submission_id: Annotated[DbId, Path()], conn: DbConnection) -> None:
    service.delete_submission(conn, submission_id)


@router.post("/submissions/{submission_id}/duplicate", response_model=SubmissionDetail, status_code=201)
def duplicate_submission(
    submission_id: Annotated[DbId, Path()], conn: DbConnection
) -> dict[str, Any]:
    return service.duplicate_submission(conn, submission_id)


@router.patch(
    "/submissions/{submission_id}/items/{drawing_id}", response_model=SubmissionItem
)
def update_item(
    submission_id: Annotated[DbId, Path()],
    drawing_id: Annotated[DbId, Path()],
    data: SubmissionItemUpdate,
    conn: DbConnection,
) -> dict[str, Any]:
    """Sửa index của một bản vẽ ngay trong lần gửi đã có."""
    return service.update_item_index(conn, submission_id, drawing_id, data.revision_index)


@router.delete("/submissions/{submission_id}/items/{drawing_id}", status_code=204)
def delete_item(
    submission_id: Annotated[DbId, Path()], drawing_id: Annotated[DbId, Path()], conn: DbConnection
) -> None:
    service.delete_item(conn, submission_id, drawing_id)


@router.get("/projects/{project_id}/submissions", response_model=list[Submission])
def list_project_submissions(project_id: str, conn: DbConnection) -> list[dict[str, Any]]:
    require_project(conn, project_id)
    return service.list_submissions(conn, [project_id], order_by="s.versand_nr")


@router.get("/projects/{project_id}/submission-items", response_model=list[SubmissionItem])
def list_project_items(project_id: str, conn: DbConnection) -> list[dict[str, Any]]:
    require_project(conn, project_id)
    return service.list_project_items(conn, project_id)


@router.post("/projects/{project_id}/submissions", response_model=SubmissionDetail, status_code=201)
def create_submission(project_id: str, data: SubmissionCreate, conn: DbConnection) -> dict[str, Any]:
    return service.create_submission(conn, project_id, data)


@router.get("/projects/{project_id}/drawings/next-index", response_model=NextIndexPreview)
def preview_next_index(
    project_id: str,
    drawing_ids: Annotated[list[DbId], Query(min_length=1)],
    conn: DbConnection,
    index_mode: IndexMode = "alphabetic",
    submission_date: date | None = None,
    before_submission_id: int | None = None,
) -> dict[str, Any]:
    """Index hiện tại và index kế tiếp (nếu đánh dấu đã sửa) của mỗi bản vẽ; không ghi gì."""
    require_project(conn, project_id)
    before_nr = None
    if before_submission_id is not None:
        boundary = conn.execute(
            "SELECT submission_date, versand_nr FROM submissions"
            " WHERE project_id = %s AND submission_id = %s",
            (project_id, before_submission_id),
        ).fetchone()
        if boundary is None:
            raise HTTPException(404, f"Submission {before_submission_id} was not found in this project.")
        submission_date = boundary["submission_date"]
        before_nr = boundary["versand_nr"]
    drawings = drawings_with_current_index(
        conn,
        project_id,
        drawing_ids,
        before_date=submission_date,
        before_submission_nr=before_nr,
    )
    return {
        "project_id": project_id,
        "next_versand_nr": (
            boundary["versand_nr"]
            if before_submission_id is not None
            else service.versand_nr_for_date(conn, project_id, submission_date)
            if submission_date
            else service.next_versand_nr(conn, project_id)
        ),
        "drawings": service.with_next_index(drawings, index_mode),
    }
