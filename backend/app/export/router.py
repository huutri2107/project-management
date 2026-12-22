"""Download Planliste files and export bills from collected hours."""

import json
from datetime import datetime
from pathlib import Path as FilePath
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Path as ApiPath, Query, Response, UploadFile
from pydantic import BaseModel, SecretStr

from app.core.db import DbConnection, DbId
from app.export.bills import MEDIA_TYPES, export_bills, hours_file, load_bill_log
from app.export.dashboard import HourTotals, ProjectDashboard, all_project_hours, project_dashboard
from app.export.hour_log import prepare_hours
from app.export.onedrive import MAX_HOURS_FILE_BYTES, download_excel
from app.export.pdf_export import (
    export_monthly_planliste_xlsx,
    export_project_planliste_xlsx,
    export_submission_pdf,
    export_submission_xlsx,
    monthly_planliste_available,
)
from app.submissions.service import submission_not_found

router = APIRouter(tags=["export"])


@router.get("/dashboard/hours", tags=["projects"])
def dashboard_hours(conn: DbConnection) -> HourTotals:
    return all_project_hours(conn)


@router.get("/projects/{project_id}/dashboard", tags=["projects"])
def dashboard(project_id: str, conn: DbConnection) -> ProjectDashboard:
    return project_dashboard(conn, project_id)


def _hours_submission(conn, submission_id):
    submission = conn.execute(
        "SELECT s.project_id, s.versand_nr, s.extra_charge_id, h.uploaded_at FROM submissions s"
        " LEFT JOIN collecting_hours_files h USING (submission_id) WHERE s.submission_id = %s",
        (submission_id,),
    ).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    return submission


def _saved_link(submission_id, submission):
    path = hours_file(submission_id, "onedrive.json")
    if not submission["uploaded_at"]:
        return None
    try:
        source = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if source["uploaded_at"] == submission["uploaded_at"].isoformat():
        return source
    return None


class OneDriveLink(BaseModel):
    url: SecretStr


@router.get("/submissions/{submission_id}/collecting-hours/onedrive")
def hours_link(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection):
    return _saved_link(submission_id, _hours_submission(conn, submission_id))


@router.delete("/submissions/{submission_id}/collecting-hours/onedrive", status_code=204)
def unlink_hours(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection) -> None:
    _lock_hours(conn, submission_id)
    hours_file(submission_id, "onedrive.json").unlink(missing_ok=True)


@router.post("/submissions/{submission_id}/collecting-hours/onedrive")
def link_hours(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection, link: OneDriveLink):
    submission = _hours_submission(conn, submission_id)
    url = link.url.get_secret_value().strip()
    return _sync_link(conn, submission_id, submission, url)


def _sync_link(conn, submission_id, submission, url, *, expected_link=None):
    if not (submission["extra_charge_id"] or "").strip():
        raise HTTPException(422, "Set ID Extra charges on this submission before linking.")
    content = download_excel(url)
    return _store_hours(conn, submission_id, submission, content, "xlsx", "OneDrive.xlsx", url, expected_link)


@router.post("/submissions/{submission_id}/collecting-hours", status_code=201)
def upload_collecting_hours(
    submission_id: Annotated[DbId, ApiPath()],
    conn: DbConnection,
    file: UploadFile = File(...),
) -> dict[str, bool]:
    """Store an Excel collecting-hours workbook against this submission."""
    submission = _hours_submission(conn, submission_id)
    extension = FilePath(file.filename or "").suffix.lower().lstrip(".")
    if extension not in {"xlsx", "xlsm"}:
        raise HTTPException(422, "Choose an Excel workbook (.xlsx or .xlsm).")
    content = file.file.read(MAX_HOURS_FILE_BYTES + 1)
    if not content:
        raise HTTPException(422, "The selected Excel file is empty.")
    if len(content) > MAX_HOURS_FILE_BYTES:
        raise HTTPException(413, "The file is too large (maximum 25 MB).")
    _store_hours(conn, submission_id, submission, content, extension,
                 FilePath(file.filename or f"collecting-hours.{extension}").name)
    return {"uploaded": True}


def _replace(path: FilePath, data: bytes):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = FilePath(tmp.name)
        tmp.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _lock_hours(conn, submission_id):
    if not conn.execute(
        "SELECT 1 FROM submissions WHERE submission_id = %s FOR UPDATE", (submission_id,)
    ).fetchone():
        raise submission_not_found(submission_id)


def _store_hours(conn, submission_id, submission, content, extension, name, url=None, expected_link=None):
    try:
        snapshot = prepare_hours(content, submission)
        if url and snapshot is None:
            raise HTTPException(422, "Link an Excel file with the seven hours columns, including NT and Submission.")
        if snapshot is not None:
            content, extension = snapshot, "xlsx"
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "The selected file is not a valid Excel workbook.") from None

    # Recheck after the download, without holding a write lock during network I/O.
    _lock_hours(conn, submission_id)
    if _hours_submission(conn, submission_id) != submission:
        raise HTTPException(409, "This submission changed during import. Reopen Collecting hours and retry.")
    if expected_link and _saved_link(submission_id, submission) != expected_link:
        raise HTTPException(409, "The link changed. Reopen Collecting hours.")
    destination = hours_file(submission_id, extension)
    destination.parent.mkdir(parents=True, exist_ok=True)
    old = conn.execute(
        "SELECT file_extension FROM collecting_hours_files WHERE submission_id = %s",
        (submission_id,),
    ).fetchone()
    uploaded = conn.execute(
        "INSERT INTO collecting_hours_files (submission_id, file_extension, original_name)"
        " VALUES (%s, %s, %s) ON CONFLICT (submission_id) DO UPDATE SET"
        " file_extension = EXCLUDED.file_extension, original_name = EXCLUDED.original_name,"
        " uploaded_at = now() RETURNING uploaded_at",
        (submission_id, extension, name),
    ).fetchone()
    _replace(destination, content)
    link_path = hours_file(submission_id, "onedrive.json")
    source = None
    if url:
        source = {"url": url, "uploaded_at": uploaded["uploaded_at"].isoformat(),
                  "nr": submission["versand_nr"], "nt": submission["extra_charge_id"]}
        _replace(link_path, json.dumps(source).encode())
    else:
        link_path.unlink(missing_ok=True)
    if old and old["file_extension"] != extension:
        hours_file(submission_id, old["file_extension"]).unlink(missing_ok=True)
    return source


def _bill_source(conn, submission_id):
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
    return row, hours_file(submission_id, row["file_extension"])


@router.post("/submissions/{submission_id}/bill-scope")
def refresh_bill_scope(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection):
    submission = _hours_submission(conn, submission_id)
    source = _saved_link(submission_id, submission)
    if source:
        if (source["nr"], source["nt"]) != (submission["versand_nr"], submission["extra_charge_id"]):
            raise HTTPException(409, "Submission number or NT changed. Check the link and sync in Collecting hours.")
        _sync_link(conn, submission_id, submission, source["url"], expected_link=source)
    return bill_scope(submission_id, conn)


@router.get("/submissions/{submission_id}/bill-scope")
def bill_scope(submission_id: Annotated[DbId, ApiPath()], conn: DbConnection):
    row, path = _bill_source(conn, submission_id)
    log = load_bill_log(path, row["extra_charge_id"])
    if not log.target:
        return None
    return {
        "current": log.target,
        "groups": [{"nr": nr, "hours": float(sum(entry.hours for entry in entries))}
                   for nr, entries in sorted(log.groups.items())],
    }


@router.get("/submissions/{submission_id}/bills.{output_format}", response_class=Response)
def download_bills(
    submission_id: Annotated[DbId, ApiPath()],
    output_format: Literal["xls", "pdf", "zip"],
    conn: DbConnection,
    numbers: Annotated[list[int] | None, Query()] = None,
) -> Response:
    row, path = _bill_source(conn, submission_id)
    filename, content = export_bills(
        path,
        row["extra_charge_id"],
        output_format,
        row["submission_date"],
        numbers,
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
def download_project_planliste(project_id: str, conn: DbConnection, edit: bool = False) -> Response:
    """Download the Planliste as Excel, built from the project's original template."""
    filename, content = export_project_planliste_xlsx(conn, project_id, edit=edit)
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
