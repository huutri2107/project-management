"""Kiểu dữ liệu vào/ra của API dự án và nạp file."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Status của lần gửi (dòng 15 trong file Planliste)
Status = Literal["V", "P", "F"]


class SubmissionRef(BaseModel):
    submission_id: int
    versand_nr: int
    submission_date: date
    status: Status


class EstimatedPlanliste(BaseModel):
    drawing_count: int = Field(strict=True, ge=0, le=2_147_483_647)


class Project(BaseModel):
    estimated_drawing_count: int | None = None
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


class DrawingFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drawing_code: Annotated[str, Field(min_length=1, max_length=200)]
    drawing_name: Annotated[str | None, Field(max_length=500)] = None

    @field_validator("drawing_code")
    @classmethod
    def trim_drawing_code(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Drawing code must not be blank")
        return value

    @field_validator("drawing_name")
    @classmethod
    def trim_drawing_name(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None


class DrawingCreate(DrawingFields):
    # Chèn ngay sau bản vẽ này; bỏ trống thì thêm vào cuối dự án
    after_drawing_id: int | None = None
    # Hoặc chèn ngay dưới dòng tiêu đề nhóm này (bản vẽ thuộc nhóm đó)
    after_section_id: int | None = None

    @model_validator(mode="after")
    def check_single_anchor(self) -> "DrawingCreate":
        if self.after_drawing_id is not None and self.after_section_id is not None:
            raise ValueError("Only one of after_drawing_id or after_section_id may be given.")
        return self


class DrawingUpdate(DrawingFields):
    pass


class DrawingMove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    direction: Literal["up", "down"]


class SectionFields(BaseModel):
    """Dòng tiêu đề nhóm trong sheet (cột A của file Planliste)."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=200)]

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Section name must not be blank")
        return value


class SectionCreate(SectionFields):
    # Chèn ngay sau tiêu đề này; bỏ trống thì thêm vào cuối dự án
    after_section_id: int | None = None


class SectionUpdate(SectionFields):
    pass


class ProjectSection(BaseModel):
    section_id: int
    name: str
    sort_order: int


class ProjectDrawing(Drawing):
    # Thứ tự trong sheet, dùng chung dãy số với dòng tiêu đề nhóm
    sort_order: int
    # Index ở lần gửi gần nhất; null nếu chưa gửi lần nào
    current_index: str | None
    last_versand_nr: int | None


class DrawingListItem(ProjectDrawing):
    """Một bản vẽ trong danh sách chung của mọi dự án."""

    project_id: str


class ProjectDetail(Project):
    has_original_planliste: bool
    drawings: list[ProjectDrawing]
    # Dòng tiêu đề nhóm, xen giữa các bản vẽ theo sort_order
    sections: list[ProjectSection]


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
