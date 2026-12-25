"""Kiểu dữ liệu vào/ra của API lần gửi (task 04)."""

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.db import DbId
from app.projects import Drawing, Status
from app.submissions.revision import IndexMode

Format = Literal["H", "S"]
Channel = Literal["P", "M", "W"]


class Submission(BaseModel):
    submission_id: int
    project_id: str
    project_name: str | None
    versand_nr: int
    submission_date: date
    duration_days: int
    subject: str
    status: Status
    format: Format
    channel: Channel
    additional_cost: bool
    extra_charge_id: str | None = None
    overtime: bool
    overtime_hours: float | None = None
    team_id: int | None = None
    team_ids: list[int] = []
    team_name: str | None = None
    has_collecting_hours: bool = False
    drawing_count: int


class Team(BaseModel):
    team_id: int
    team_name: str


class TeamCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_name: Annotated[str, Field(min_length=1, max_length=80)]

    @field_validator("team_name")
    @classmethod
    def trim_team_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("team_name must not be blank")
        return value


class SubmissionDrawing(Drawing):
    revision_index: str


class SubmissionDetail(Submission):
    note: str
    extra_notes: list[str | None]
    drawing_teams: dict[int, int]
    team_names: dict[int, str]
    drawings: list[SubmissionDrawing]


class SubmissionItem(BaseModel):
    submission_id: int
    drawing_id: int
    revision_index: str


class SubmissionItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Cùng quy tắc với CHECK constraint của submission_items
    revision_index: str

    @field_validator("revision_index")
    @classmethod
    def valid_index(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"0|[1-9][0-9]*|[a-z]+", value):
            raise ValueError("Index must be 0, a number without leading zeros, or lowercase letters.")
        return value


class TeamAssignments(BaseModel):
    team_ids: list[DbId] | None = None
    drawing_teams: dict[DbId, DbId] = {}


class SubmissionCreate(TeamAssignments):
    # extra="forbid": versand_nr và index do app tính, gửi lên là lỗi chứ không lặng lẽ bỏ qua
    model_config = ConfigDict(extra="forbid")

    # File Excel chỉ lưu năm 2 chữ số, nên chỉ nhận 2000-2099
    submission_date: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]
    subject: Annotated[str, Field(max_length=200)] = ""
    note: str = ""
    extra_notes: list[str | None] = []
    status: Status
    format: Format
    channel: Channel
    index_mode: IndexMode = "alphabetic"
    additional_cost: bool = False
    extra_charge_id: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    overtime: bool = False
    overtime_hours: Annotated[float, Field(gt=0)] | None = None
    team_id: DbId | None = None
    drawing_ids: Annotated[list[DbId], Field(min_length=1)]
    # Các bản vẽ (trong drawing_ids) đã được sửa, nên sang chữ kế tiếp
    revised_ids: list[DbId] = []

    @field_validator("drawing_ids")
    @classmethod
    def no_duplicates(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("drawing_ids contains duplicates")
        return ids

    @field_validator("extra_charge_id")
    @classmethod
    def trim_extra_charge_id(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None

    @model_validator(mode="after")
    def revised_are_sent(self) -> "SubmissionCreate":
        if not set(self.revised_ids) <= set(self.drawing_ids):
            raise ValueError("revised_ids must be a subset of drawing_ids")
        if not self.overtime and self.overtime_hours is not None:
            raise ValueError("Overtime hours require Overtime to be selected.")
        if not self.additional_cost and self.extra_charge_id is not None:
            raise ValueError("An Extra charges ID requires Extra charges to be selected.")
        return self


class SubmissionNoteUpdate(TeamAssignments):
    model_config = ConfigDict(extra="forbid")

    note: str
    extra_notes: list[str | None] | None = None


class SubmissionUpdate(TeamAssignments):
    model_config = ConfigDict(extra="forbid")

    submission_date: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]
    subject: Annotated[str, Field(max_length=200)] = ""
    note: str | None = None
    extra_notes: list[str | None] | None = None
    status: Status
    additional_cost: bool = False
    extra_charge_id: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    overtime: bool = False
    overtime_hours: Annotated[float, Field(gt=0)] | None = None
    team_id: DbId | None = None
    index_mode: IndexMode = "alphabetic"
    drawing_ids: Annotated[list[DbId], Field(min_length=1)]
    revised_ids: list[DbId] = []

    @field_validator("drawing_ids")
    @classmethod
    def no_duplicate_update_drawings(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("drawing_ids contains duplicates")
        return ids

    @field_validator("extra_charge_id")
    @classmethod
    def trim_update_extra_charge_id(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None

    @model_validator(mode="after")
    def revised_update_drawings_are_sent(self) -> "SubmissionUpdate":
        if not set(self.revised_ids) <= set(self.drawing_ids):
            raise ValueError("revised_ids must be a subset of drawing_ids")
        if not self.overtime and self.overtime_hours is not None:
            raise ValueError("Overtime hours require Overtime to be selected.")
        if not self.additional_cost and self.extra_charge_id is not None:
            raise ValueError("An Extra charges ID requires Extra charges to be selected.")
        return self


class SubmissionDurationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_days: Annotated[int, Field(ge=1, le=365)]
    anchor: Literal["start", "end"] = "start"


class SubmissionDone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    utc_offset_minutes: Annotated[int, Field(ge=-720, le=840)]
    expected_ids: Annotated[list[DbId], Field(min_length=1)]
    done_ids: list[DbId]


class SubmissionDateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_date: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]


class ShiftItem(SubmissionDateUpdate):
    submission_id: DbId
    project_id: str


class TimelineShift(BaseModel):
    days: Annotated[int, Field(ge=-36525, le=36525)]
    items: Annotated[list[ShiftItem], Field(min_length=2)]

    @model_validator(mode="after")
    def validate_shift(self):
        if not self.days or len({s.submission_id for s in self.items}) != len(self.items):
            raise ValueError("Select distinct submissions and a different date.")
        if any(not date(2000, 1, 1).toordinal() <= s.submission_date.toordinal() + self.days
               <= date(2099, 12, 31).toordinal() for s in self.items):
            raise ValueError("All dates must remain between 2000 and 2099.")
        return self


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
