"""Xuất PDF Planliste (task 07): GET /submissions/{id}/pdf."""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Path, Response

from app.core.db import DbConnection, DbId
from app.export.pdf_export import export_submission_pdf

router = APIRouter(tags=["export"])


@router.get(
    "/submissions/{submission_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_pdf(submission_id: Annotated[DbId, Path()], conn: DbConnection) -> Response:
    """Planliste gồm các lần gửi từ 1 tới lần gửi này, tên `<ProjektID>_Versand<NN>.pdf`."""
    filename, content = export_submission_pdf(conn, submission_id)
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
