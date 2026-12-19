"""Download Planliste files and export bills from collected hours."""

from datetime import datetime
from io import BytesIO
from pathlib import Path as FilePath
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Path as ApiPath, Query, Response, UploadFile
from openpyxl import load_workbook

from app.core.db import DbConnection, DbId
from app.export.bills import MEDIA_TYPES, export_bills, hours_file
from app.export.dashboard import HourTotals, ProjectDashboard, all_project_hours, project_dashboard
from app.export.pdf_export import (
    export_monthly_planliste_xlsx,
    export_project_planliste_xlsx,
    export_submission_pdf,
    export_submission_xlsx,
    monthly_planliste_available,
)
from app.submissions.service import submission_not_found

router = APIRouter(tags=["export"])
MAX_HOURS_FILE_BYTES = 25 * 1024 * 1024


@router.get("/dashboard/hours", tags=["projects"])
def dashboard_hours(conn: DbConnection) -> HourTotals:
    return all_project_hours(conn)


@router.get("/projects/{project_id}/dashboard", tags=["projects"])
def dashboard(project_id: str, conn: DbConnection) -> ProjectDashboard:
    return project_dashboard(conn, project_id)


@router.post("/submissions/{submission_id}/collecting-hours", status_code=201)
def upload_collecting_hours(
    submission_id: Annotated[DbId, ApiPath()],
    conn: DbConnection,
    file: UploadFile = File(...),
) -> dict[str, bool]:
    """Store an Excel collecting-hours workbook against this submission."""
    submission = conn.execute(
        "SELECT versand_nr FROM submissions WHERE submission_id = %s", (submission_id,)
    ).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    extension = FilePath(file.filename or "").suffix.lower().lstrip(".")
    if extension not in {"xlsx", "xlsm"}:
        raise HTTPException(422, "Choose an Excel workbook (.xlsx or .xlsm).")
    content = file.file.read(MAX_HOURS_FILE_BYTES + 1)
    if not content:
        raise HTTPException(422, "The selected Excel file is empty.")
    if len(content) > MAX_HOURS_FILE_BYTES:
        raise HTTPException(413, "The file is too large (maximum 25 MB).")
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, keep_vba=extension == "xlsm")
        workbook.close()
    except Exception:
        raise HTTPException(422, "The selected file is not a valid Excel workbook.") from None

    destination = hours_file(submission_id, extension)
    destination.parent.mkdir(parents=True, exist_ok=True)
    old = conn.execute(
        "SELECT file_extension FROM collecting_hours_files WHERE submission_id = %s",
        (submission_id,),
    ).fetchone()
    destination.write_bytes(content)
    conn.execute(
        "INSERT INTO collecting_hours_files (submission_id, file_extension, original_name)"
        " VALUES (%s, %s, %s) ON CONFLICT (submission_id) DO UPDATE SET"
        " file_extension = EXCLUDED.file_extension, original_name = EXCLUDED.original_name,"
        " uploaded_at = now()",
        (submission_id, extension, FilePath(file.filename or f"collecting-hours.{extension}").name),
    )
    if old and old["file_extension"] != extension:
        hours_file(submission_id, old["file_extension"]).unlink(missing_ok=True)
    return {"uploaded": True}


@router.get("/submissions/{submission_id}/bills.{output_format}", response_class=Response)
def download_bills(
    submission_id: Annotated[DbId, ApiPath()],
    output_format: Literal["xls", "pdf", "zip"],
    conn: DbConnection,
) -> Response:
    row = conn.execute(
        "SELECT s.extra_charge_id, s.submission_date, h.file_extension"
        " FROM submissions s LEFT JOIN collecting_hours_files h USING (submission_id)"
        " WHERE s.submission_id = %s",
        (submission_id,),
    ).fetchone()
    if row is None:
        raise submission_not_found(submission_id)
    if not row["file_extension"]:
        raise HTTPException(409, "Upload a Collecting hours workbook before exporting bills.")
    filename, content = export_bills(
        hours_file(submission_id, row["file_extension"]),
        row["extra_charge_id"],
        output_format,
        row["submission_date"],
    )
    return Response(
        content,
        media_type=MEDIA_TYPES[output_format],
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get(
    "/submissions/{submission_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_pdf(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection) -> Response:
    """Planliste gồm các lần gửi từ 1 tới lần gửi này, tên `<ProjektID>_Versand<NN>.pdf`."""
    filename, content = export_submission_pdf(conn, submission_id)
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get(
    "/submissions/{submission_id}/xlsx",
    response_class=Response,
    responses={200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}},
)
def download_xlsx(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection) -> Response:
    """Download the project's Excel workbook filled through the selected submission."""
    filename, content = export_submission_xlsx(conn, submission_id)
    return Response(
        content,
        media_type=(
            "application/vnd.ms-excel.sheet.macroEnabled.12"
            if filename.endswith(".xlsm")
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get(
    "/projects/{project_id}/planliste.xlsx",
    response_class=Response,
    responses={200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}},
)
def download_project_planliste(project_id: str, conn: DbConnection) -> Response:
    """Download the Planliste as Excel, built from the project's original template."""
    filename, content = export_project_planliste_xlsx(conn, project_id)
    media_type = (
        "application/vnd.ms-excel.sheet.macroEnabled.12"
        if filename.endswith(".xlsm")
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get(
    "/projects/{project_id}/monthly-planliste-availability",
    tags=["projects"],
)
def check_monthly_planliste_availability(
    project_id: str,
    conn: DbConnection,
    month: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
) -> dict[str, bool]:
    try:
        month_start = datetime.strptime(month, "%Y-%m").date()
    except ValueError:
        raise HTTPException(422, "Month must use YYYY-MM format.") from None
    return {"available": monthly_planliste_available(conn, project_id, month_start)}


@router.get(
    "/projects/{project_id}/monthly-planliste.xlsx",
    response_class=Response,
    responses={200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}},
)
def download_monthly_planliste(
    project_id: str,
    conn: DbConnection,
    month: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
) -> Response:
    """Export through the month's last submission and highlight first-sent drawings in columns A:C."""
    try:
        month_start = datetime.strptime(month, "%Y-%m").date()
    except ValueError:
        raise HTTPException(422, "Month must use YYYY-MM format.") from None
    filename, content = export_monthly_planliste_xlsx(conn, project_id, month_start)
    media_type = (
        "application/vnd.ms-excel.sheet.macroEnabled.12"
        if filename.endswith(".xlsm")
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
