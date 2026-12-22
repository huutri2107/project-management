"""Build the GHA time sheet from a Project Detail hours export."""

import json
import re
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from io import BytesIO
from itertools import groupby
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from openpyxl import load_workbook
from openpyxl.utils.datetime import to_excel

from app.core.db import workspace_dir
from app.export.pdf_export import run_render_script

TEMPLATE = Path(__file__).with_name("bills_template.xls")
BILL_RENDERER = Path(__file__).with_name("render_bills.py")
REQUIRED = {"date", "user_name", "project", "task", "hour"}
HOURLY_RATE = 25
DAILY_LIMIT = Decimal(8)
MAX_BILL_ROWS = 65523  # Reserve four header rows and nine rows for totals and signature.
VIETNAM_TZ = timezone(timedelta(hours=7))
MEDIA_TYPES = {"xls": "application/vnd.ms-excel", "pdf": "application/pdf", "zip": "application/zip"}


def _work_date(value: object, row: int) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            continue
    raise HTTPException(422, f"Invalid date on row {row} of the hours file.")


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def charge_key(value: object) -> str:
    text = re.sub(r"^Mehrkostenstelle\s*:\s*", "", _text(value), flags=re.I)
    return " ".join(text.casefold().split())


def _work_hours(value: object, number: int) -> Decimal:
    try:
        hours = Decimal(_text(value).replace(",", "."))
    except InvalidOperation:
        raise HTTPException(422, f"Invalid hours on row {number} of the hours file.") from None
    if not hours.is_finite() or hours < 0 or hours > MAX_BILL_ROWS * DAILY_LIMIT:
        raise HTTPException(422, f"Invalid hours on row {number} of the hours file.")
    return hours


@dataclass(frozen=True)
class HourEntry:
    user_name: str
    day: date
    task: str
    description: str
    hours: Decimal

    @property
    def display_name(self) -> str:
        return re.sub(r"[._]+", " ", self.user_name).title()


@dataclass
class HoursLog:
    project: str
    target: int
    charge: str
    groups: dict[int, list[HourEntry]]

    def select(self, numbers: list[int] | None = None) -> list[HourEntry]:
        selected = set(numbers) if numbers is not None else {self.target}
        if not selected or not selected.issubset(self.groups):
            raise HTTPException(422, "Choose submissions from the uploaded hours file.")
        return [item for nr in sorted(selected) for item in self.groups[nr]]


def read_log(content: bytes) -> HoursLog:
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
    try:
        sheet = workbook["Project Detail"] if "Project Detail" in workbook else workbook.active
        rows = sheet.iter_rows(values_only=True)
        header = [_text(cell).lower() for cell in next(rows, ())]
        missing = REQUIRED.difference(header)
        if missing:
            raise HTTPException(422, "Missing hours columns: " + ", ".join(sorted(missing)))
        if any(header.count(key) > 1 for key in REQUIRED | {"description"}):
            raise HTTPException(422, "The hours file has duplicate column headers.")
        groups: dict[int, list[HourEntry]] = {}
        scoped = {"log_target", "log_submission", "log_nt"}.issubset(header)
        count = target = 0
        charge = ""
        project = ""
        for number, values in enumerate(rows, 2):
            if not any(_text(value) for value in values):
                continue
            record = dict(zip(header, values))
            name = _text(record["user_name"])
            code = _text(record["project"])
            if not name or not code:
                raise HTTPException(422, f"Missing user_name or project on row {number}.")
            if project and code != project:
                raise HTTPException(422, "Please upload hours for a single project and NT number.")
            project = code
            nr = 0
            if scoped:
                nr = int(record["log_submission"])
                key = (int(record["log_target"]), _text(record["log_nt"]))
                if count and key != (target, charge):
                    raise HTTPException(422, "Inconsistent NT or submission in the hours file.")
                target, charge = key
            if count >= MAX_BILL_ROWS:
                raise HTTPException(422, "The hours file exceeds the Excel .xls row limit.")
            count += 1
            groups.setdefault(nr, []).append(
                HourEntry(
                    user_name=name.casefold(),
                    day=_work_date(record["date"], number),
                    task=_text(record["task"]),
                    description=_text(record.get("description")),
                    hours=_work_hours(record["hour"], number),
                )
            )
        if target not in groups:
            raise HTTPException(422, "The hours file contains no time entries.")
        return HoursLog(project, target, charge, groups)
    finally:
        workbook.close()


def hours_file(submission_id: int, extension: str) -> Path:
    return workspace_dir() / "collecting-hours" / f"{submission_id}.{extension}"


@lru_cache(maxsize=256)
def collected_hours(path: Path, modified_ns: int, size: int, extra_charge: str | None = None) -> Decimal:
    """Cache only the sum. A replacement workbook changes the cache key."""
    entries = load_bill_log(path, extra_charge).select()
    return sum((entry.hours for entry in entries), Decimal(0))


def _assign_drawings(entries: list[HourEntry]) -> list[HourEntry]:
    """Credit each drawing to its largest contributor, breaking ties in file order."""
    totals: dict[str, dict[str, Decimal]] = {}
    for entry in entries:
        if entry.task:
            workers = totals.setdefault(entry.task.casefold(), {})
            workers[entry.user_name] = workers.get(entry.user_name, Decimal(0)) + entry.hours

    # max keeps the first inserted worker when several workers have the same total.
    owners = {task: max(workers, key=workers.__getitem__) for task, workers in totals.items()}
    return [
        replace(entry, user_name=owners[entry.task.casefold()]) if entry.task else entry
        for entry in entries
    ]


def _workday_on_or_before(day: date) -> date:
    return day - timedelta(days=max(0, day.weekday() - 4))


def _drawing_totals(entries: Iterable[HourEntry], submission_date: date) -> Iterator[HourEntry]:
    """Anchor each drawing to its most recent recorded edit on or before submission."""
    drawings: dict[str | int, list[HourEntry]] = {}
    for index, row in enumerate(entries):
        # Missing drawing codes do not identify a shared drawing.
        drawings.setdefault(row.task.casefold() or index, []).append(row)

    for rows in drawings.values():
        latest = max((row.day for row in rows if row.day <= submission_date), default=submission_date)
        descriptions = dict.fromkeys(row.description for row in rows if row.description)
        yield replace(
            rows[0],
            day=_workday_on_or_before(latest),
            description="\n".join(descriptions),
            hours=sum((row.hours for row in rows), Decimal(0)),
        )


def _schedule_worker(entries: Iterable[HourEntry], submission_date: date) -> Iterator[HourEntry]:
    """Book the latest possible workdays, keeping each drawing's hours together."""
    drawings = sorted(
        _drawing_totals(entries, submission_date),
        key=lambda row: (row.day, row.hours),
        reverse=True,
    )
    # Dates are opened newest first. Only short drawings can share an existing day.
    free: dict[date, Decimal] = {}
    unused = submission_date
    for drawing in drawings:
        if drawing.day <= unused:
            free.clear()  # All previously opened dates are later than this edit.
        remaining = drawing.hours
        if remaining < DAILY_LIMIT:
            day = next(
                (day for day, space in free.items() if day <= drawing.day and space >= remaining),
                None,
            )
            if day is not None:
                free[day] -= remaining
                if not free[day]:
                    del free[day]
                yield replace(drawing, day=day)
                continue

        unused = min(unused, drawing.day)
        while True:
            if unused < date(1900, 1, 1):
                raise HTTPException(422, "The hours cannot fit within the Excel date range.")
            hours = min(remaining, DAILY_LIMIT)
            yield replace(drawing, day=unused, hours=hours)
            if hours < DAILY_LIMIT:
                free[unused] = DAILY_LIMIT - hours
            remaining -= hours
            unused = _workday_on_or_before(unused - timedelta(days=1))
            if not remaining:
                break


def _allocate_hours(entries: list[HourEntry], submission_date: date) -> list[HourEntry]:
    allocated = []
    ordered = sorted(entries, key=lambda row: row.user_name.casefold())
    for _, worker in groupby(ordered, key=lambda row: row.user_name.casefold()):
        for row in _schedule_worker(worker, submission_date):
            if len(allocated) >= MAX_BILL_ROWS:
                raise HTTPException(422, "The adjusted hours exceed the Excel .xls row limit.")
            allocated.append(row)

    return sorted(allocated, key=lambda row: (
        row.display_name.casefold(), row.day, row.task.casefold()
    ))


def _safe_stem(value: str) -> str:
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", value).strip(". ")[:150].rstrip(". ")
    if re.match(r"^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", stem, re.I):
        return "_" + stem
    return stem


def load_bill_log(source: Path, extra_charge: str | None) -> HoursLog:
    try:
        log = read_log(source.read_bytes())
    except FileNotFoundError:
        raise HTTPException(409, "The hours file is missing. Please upload it again.") from None
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Could not read the hours sheet.") from exc
    if log.charge and log.charge != charge_key(extra_charge):
        raise HTTPException(409, "ID Extra charges changed. Import the hours file again.")
    return log


def export_bills(
    source: Path, extra_charge: str | None, output_format: str, submission_date: date,
    numbers: list[int] | None = None,
) -> tuple[str, bytes]:
    charge = re.sub(r"^Mehrkostenstelle\s*:\s*", "", (extra_charge or "").strip(), flags=re.I)
    name = _safe_stem(charge)
    if not name:
        raise HTTPException(422, "ID Extra charges is required to export bills.")

    bill_date = datetime.now(VIETNAM_TZ).strftime("%d.%m.%Y")
    log = load_bill_log(source, extra_charge)
    project, entries = log.project, log.select(numbers)

    adjusted = _allocate_hours(_assign_drawings(entries), submission_date)
    job = {
        "source": str(TEMPLATE),
        "project": re.sub(r"[-_ ]NT[-_ ]?\d+$", "", project, flags=re.I),
        "charge": charge,
        "date": bill_date,
        "rows": [
            (
                entry.display_name,
                to_excel(entry.day),
                entry.task,
                entry.description,
                float(entry.hours),
            )
            for entry in adjusted
        ],
        "rate": HOURLY_RATE,
        "format": output_format,
    }
    with tempfile.TemporaryDirectory(prefix="bills-") as directory:
        work = Path(directory)
        job_file = work / "job.json"
        job_file.write_text(json.dumps(job), encoding="utf-8")
        run_render_script(job_file, BILL_RENDERER)
        if output_format != "zip":
            return f"{name}.{output_format}", (work / f"bill.{output_format}").read_bytes()
        archive = BytesIO()
        with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
            for extension in ("xls", "pdf"):
                bundle.write(work / f"bill.{extension}", f"{name}.{extension}")
        return f"{name}.zip", archive.getvalue()
