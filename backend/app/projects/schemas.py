"""Kiểu dữ liệu vào/ra của API dự án và nạp file."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

# Status của lần gửi (dòng 15 trong file Planliste)
Status = Literal["V", "P", "F"]


class SubmissionRef(BaseModel):
    submission_id: int
    versand_nr: int
    submission_date: date
    status: Status


class Project(BaseModel):
    project_id: str
    project_name: str | None
    start_date: date | None
    recipient: str | None
    drawing_count: int
    submission_count: int
    # Lần gửi có Versand Nr lớn nhất (không nhất thiết có ngày muộn nhất)
    last_submission: SubmissionRef | None


class Drawing(BaseModel):
    drawing_id: int
    drawing_code: str
    drawing_name: str | None
    section: str | None


class ProjectDrawing(Drawing):
    # Index ở lần gửi gần nhất; null nếu chưa gửi lần nào
    current_index: str | None
    last_versand_nr: int | None


class DrawingListItem(ProjectDrawing):
    """Một bản vẽ trong danh sách chung của mọi dự án."""

    project_id: str


class ProjectDetail(Project):
    drawings: list[ProjectDrawing]


class SkippedRowOut(BaseModel):
    excel_row: int
    text: str


class DrawingOut(BaseModel):
    excel_row: int
    drawing_code: str
    drawing_name: str | None
    section: str | None


class ImportSummary(BaseModel):
    project_id: str
    project_name: str | None
    drawing_count: int
    submission_count: int
    item_count: int
    skipped_rows: list[SkippedRowOut]
    warnings: list[str]


class ImportPreview(ImportSummary):
    start_date: date | None
    recipient: str | None
    drawings: list[DrawingOut]
