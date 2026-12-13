"""Kiểu dữ liệu vào/ra của API lần gửi (task 04)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.db import DbId
from app.projects import Drawing, Status

Format = Literal["H", "S"]
Channel = Literal["P", "M", "W"]


class Submission(BaseModel):
    submission_id: int
    project_id: str
    project_name: str | None
    versand_nr: int
    submission_date: date
    duration_days: int
    status: Status
    format: Format
    channel: Channel
    drawing_count: int


class SubmissionDrawing(Drawing):
    revision_index: str


class SubmissionDetail(Submission):
    drawings: list[SubmissionDrawing]


class SubmissionItem(BaseModel):
    submission_id: int
    drawing_id: int
    revision_index: str


class SubmissionCreate(BaseModel):
    # extra="forbid": versand_nr và index do app tính, gửi lên là lỗi chứ không lặng lẽ bỏ qua
    model_config = ConfigDict(extra="forbid")

    # File Excel chỉ lưu năm 2 chữ số, nên chỉ nhận 2000-2099
    submission_date: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]
    status: Status
    format: Format
    channel: Channel
    drawing_ids: Annotated[list[DbId], Field(min_length=1)]
    # Các bản vẽ (trong drawing_ids) đã được sửa, nên sang chữ kế tiếp
    revised_ids: list[DbId] = []

    @field_validator("drawing_ids")
    @classmethod
    def no_duplicates(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("drawing_ids contains duplicates")
        return ids

    @model_validator(mode="after")
    def revised_are_sent(self) -> "SubmissionCreate":
        if not set(self.revised_ids) <= set(self.drawing_ids):
            raise ValueError("revised_ids must be a subset of drawing_ids")
        return self


class SubmissionDurationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_days: Annotated[int, Field(ge=1, le=365)]


class NextIndex(BaseModel):
    drawing_id: int
    drawing_code: str
    current_index: str | None
    # Index nhận được nếu đánh dấu đã sửa (chưa gửi lần nào: '0'); None khi đã hết chữ
    next_index: str | None


class NextIndexPreview(BaseModel):
    project_id: str
    # Số dự kiến: chỉ chốt khi lưu, người khác có thể tạo lần gửi trước
    next_versand_nr: int
    drawings: list[NextIndex]
