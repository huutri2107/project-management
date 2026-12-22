from io import BytesIO
from zipfile import ZipFile

from openpyxl import Workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.db import connect
from app.export.bills import hours_file, load_bill_log
from app.export.hour_log import COLUMNS


def log_book(rows, header=COLUMNS):
    book = Workbook()
    book.active.title = "Notes"
    sheet = book.create_sheet("Times")
    sheet.append(["Timesheet"])
    sheet.append([None, *header])
    for row in rows:
        sheet.append([None, *row])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def test_log_import_and_export(database, client):
    content = planliste_bytes({"G35": 0, "H32": "a"})
    assert client.post("/api/projects/import/confirm", files={"file": ("p.xlsx", content)}).status_code == 201
    with connect() as conn:
        conn.execute("UPDATE submissions SET additional_cost=true, extra_charge_id='NT01'")
        ids = [s["submission_id"] for s in conn.execute("SELECT submission_id FROM submissions ORDER BY versand_nr")]
    first, second = [f"/api/submissions/{sid}" for sid in ids]
    rows = [
        ["NT01", "An", "0070", "21/12/2026", "2,5", "Sửa sàn", "001"],
        ["NT02", "An", "0070", "21/12/2026", 100, "Other", 2],
        [" nt01 ", "Chi", "0071", "22/12/2026", 3, None, "#2"],
        ["NT01", "Tri", "0071", "23/12/2026", 1, "Edit", 2],
        ["NT01", "Tri", "0071", "23/12/2026", 0, None, 2],
    ]

    def upload(url, data):
        return client.post(url + "/collecting-hours", files={"file": ("log.xlsx", data)})

    assert upload(first, log_book(rows)).status_code == 201
    rev = log_book([r[::-1] for r in rows], [c.upper() for c in COLUMNS[::-1]])
    assert upload(second, rev).status_code == 201
    assert client.get("/api/dashboard/hours").json()["nt_hours"] == 6.5
    assert client.get(second + "/bill-scope").json() == {
        "current": 2, "groups": [{"nr": 1, "hours": 2.5}, {"nr": 2, "hours": 4}],
    }
    log = load_bill_log(hours_file(ids[1], "xlsx"), "NT01")
    assert log.project == PROJECT_ID
    assert len(log.select()) == 3
    assert log.select([1])[0].task == "0070"
    assert log.select([1])[0].description == "Sửa sàn"
    assert sum(entry.hours for entry in log.select([1, 2, 1])) == 6.5
    assert client.get(second + "/bills.zip?numbers=99").status_code == 422
    for invalid in [rows[:2], [rows[1]], [rows[2][:4] + [-1, "", 2]], [rows[2][:-1] + [""]], []]:
        assert upload(second, log_book(invalid)).status_code == 422
    assert upload(second, log_book(rows, COLUMNS[:-1])).status_code == 422
    assert upload(second, log_book(rows, [*COLUMNS, "NT"])).status_code == 422
    assert client.get("/api/dashboard/hours").json()["nt_hours"] == 6.5
    result = client.get(second + "/bills.zip?numbers=1&numbers=2")
    assert result.status_code == 200, result.text[:300] if not result.is_success else ""
    with ZipFile(BytesIO(result.content)) as archive:
        assert archive.read("NT01.pdf").startswith(b"%PDF")
        assert archive.read("NT01.xls").startswith(b"\xd0\xcf")
