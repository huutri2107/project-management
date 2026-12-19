"""Điền các lần gửi vào file Excel Planliste rồi xuất sheet ra PDF bằng LibreOffice (UNO).

app.export.pdf_export chạy script này bằng Python hệ thống (module `uno` không import được từ Python
của app), nên ở đây chỉ dùng thư viện chuẩn và `uno`:

    /usr/bin/python3 render_planliste.py job.json

`job.json` nằm trong thư mục tạm của một lần xuất. File Excel không được lưu lại: mọi thay đổi
chỉ nằm trong bộ nhớ của LibreOffice.
"""

import json
import subprocess
import sys
import time
import uuid
from itertools import groupby
from pathlib import Path

import uno
from com.sun.star.beans import PropertyValue
from com.sun.star.connection import NoConnectException

# Không bao giờ cập nhật liên kết ngoài (file mẫu có liên kết tới ổ mạng), cũng không hỏi
PROFILE_XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Calc/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>1</value></prop></item>
</oor:items>
"""

# Dòng thông tin của mỗi lần gửi (tính từ 1): Versand Nr và ngày; Status, Format, Ausgabe
SEND_HEADER_ROWS = ((6, 9), (15, 17))
# CellFlags VALUE | DATETIME | STRING | FORMULA: chỉ xoá nội dung, giữ định dạng và dropdown
CELL_CONTENTS = 1 | 2 | 4 | 16

# Hiệu chỉnh để bản in trùng với Excel, đo trên LibreOffice 26.8.3 (phiên bản cố định trong Dockerfile)
# và file mẫu; xem docs/reports/spike-render-pdf.md. Đổi phiên bản LibreOffice thì phải đo lại.
REPEATED_ROWS = 20  # dòng 1..20 lặp ở mỗi trang
REPEATED_ROW_FACTOR = 0.967
DATA_ROW_HEIGHT = 450  # 1/100 mm
CALIBRATED_DATA_ROW_HEIGHT = 452
COLUMN_WIDTH_FACTOR = 0.994
TOP_MARGIN_EXTRA = 21
FOOTER_MARGIN = 254
BODY_BOTTOM_RESERVE = -55  # ngắt trang trùng Excel khi nằm trong khoảng -90..-15


def properties(**values):
    return tuple(PropertyValue(Name=name, Value=value) for name, value in values.items())


def start_office(work_dir):
    """Một soffice riêng cho mỗi lần xuất, profile trong thư mục tạm, nối qua pipe UNO."""
    profile = work_dir / "profile"
    (profile / "user").mkdir(parents=True)
    (profile / "user" / "registrymodifications.xcu").write_text(PROFILE_XCU, encoding="utf-8")
    pipe = f"planliste_{uuid.uuid4().hex}"
    process = subprocess.Popen(
        ["soffice", "--headless", "--invisible", "--nologo", "--norestore", "--nodefault",
         "--nofirststartwizard", f"-env:UserInstallation={profile.as_uri()}",
         f"--accept=pipe,name={pipe};urp;"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    while True:  # thời gian chờ tối đa do app.export.pdf_export giới hạn
        try:
            context = resolver.resolve(f"uno:pipe,name={pipe};urp;StarOffice.ComponentContext")
            break
        except NoConnectException:
            if process.poll() is not None:
                raise RuntimeError(f"soffice exited during startup, code {process.returncode}")
            time.sleep(0.1)
    desktop = context.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", context)
    return process, desktop


def insert_send_columns(sheet, au, count):
    """Chèn cột BÊN TRONG vùng gửi (trước cột cuối) để công thức cột D và vùng in tự giãn ra.

    Định dạng sao từ cột bên trái, một cột gửi thường; cột cuối giữ viền phải và chữ đỏ đậm.
    """
    sheet.Columns.insertByIndex(au, count)
    neighbour = au - 1
    last_row = sheet.getPrintAreas()[0].EndRow
    source = sheet.getCellRangeByPosition(neighbour, 0, neighbour, last_row).getRangeAddress()
    for column in range(au, au + count):
        sheet.copyRange(sheet.getCellByPosition(column, 0).getCellAddress(), source)
        sheet.Columns.getByIndex(column).Width = sheet.Columns.getByIndex(neighbour).Width


def fill(doc, sheet, job):
    """Xoá trắng mọi lần gửi có trong file rồi ghi lại từ dữ liệu của job."""
    first = job["first_send_column"] - 1  # UNO đánh số từ 0
    last = job["last_send_column"] - 1
    # A project template may already contain more than the standard G:AU send
    # columns. Find its actual last used Versand column before deciding whether
    # to insert columns; otherwise old headers survive beside the regenerated
    # submissions and appear as duplicate Versand numbers in the PDF.
    print_end = sheet.getPrintAreas()[0].EndColumn
    header_end = max(last, print_end)
    headers = sheet.getCellRangeByPosition(
        first, SEND_HEADER_ROWS[0][0] - 1, header_end, SEND_HEADER_ROWS[0][0] - 1
    ).getDataArray()[0]
    used_send_columns = [
        first + offset
        for offset, value in enumerate(headers)
        if isinstance(value, (int, float)) and value > 0 and int(value) == value
    ]
    existing_last = max([last, *used_send_columns])
    existing_count = existing_last - first + 1
    extra = max(0, job["send_count"] - existing_count)

    doc.lockControllers()
    doc.enableAutomaticCalculation(False)
    if extra:
        insert_send_columns(sheet, last, extra)
    end_row = sheet.getPrintAreas()[0].EndRow + 1
    existing_last_after_insert = existing_last + extra if existing_last >= last else existing_last
    new_last = first + job["send_count"] - 1
    clear_last = max(last + extra, existing_last_after_insert, new_last)
    for top, bottom in (*SEND_HEADER_ROWS, (job["first_drawing_row"], end_row)):
        sheet.getCellRangeByPosition(first, top - 1, clear_last, bottom - 1).clearContents(CELL_CONTENTS)
    for row, column, value in job["cells"]:
        cell = sheet.getCellByPosition(column - 1, row - 1)
        if isinstance(value, str):
            cell.setString(value)
        else:
            cell.setValue(value)
    if job.get("mark_column") is not None:
        sheet.getCellRangeByPosition(
            job["mark_column"] - 1,
            SEND_HEADER_ROWS[0][0] - 1,
            job["mark_column"] - 1,
            end_row - 1,
        ).CharColor = 0xFF0000
    # Phải bật lại trước calculateAll, nếu không định dạng có điều kiện (cột E) không được tính lại
    doc.enableAutomaticCalculation(True)
    doc.calculateAll()
    doc.unlockControllers()


def calibrate_sizes(sheet, page_style):
    area = sheet.getPrintAreas()[0]
    for index in range(REPEATED_ROWS):
        row = sheet.Rows.getByIndex(index)
        row.Height = round(row.Height * REPEATED_ROW_FACTOR)

    def is_data_row(index):
        row = sheet.Rows.getByIndex(index)
        return row.IsVisible and row.Height == DATA_ROW_HEIGHT

    # Gán theo từng khối dòng liền nhau, nhanh hơn từng dòng
    for matches, block in groupby(range(REPEATED_ROWS, area.EndRow + 1), is_data_row):
        if matches:
            rows = list(block)
            sheet.getCellRangeByPosition(0, rows[0], 0, rows[-1]).Rows.Height = CALIBRATED_DATA_ROW_HEIGHT

    for index in range(area.EndColumn + 1):
        column = sheet.Columns.getByIndex(index)
        column.Width = round(column.Width * COLUMN_WIDTH_FACTOR)
    page_style.TopMargin += TOP_MARGIN_EXTRA


def fix_footer(sheet, style):
    """File đặt lề chân trang lớn hơn lề dưới: LibreOffice tính ra chân trang cao âm và không in
    "Seite x von y". Đặt chân trang vào trong phần lề dưới.

    LibreOffice co chiều cao chân trang theo tỷ lệ trang nhưng không co lề, nên phải chia cho tỷ lệ.
    """
    if not style.FooterIsOn or style.FooterHeight > 0:
        return
    body_bottom = style.BottomMargin + style.FooterHeight
    area = sheet.getPrintAreas()[0]
    table_width = sum(sheet.Columns.getByIndex(c).Width for c in range(area.StartColumn, area.EndColumn + 1))
    printable_width = style.Width - style.LeftMargin - style.RightMargin
    scale = int(100 * min(1.0, printable_width / table_width)) / 100
    style.FooterIsDynamicHeight = False
    style.FooterBodyDistance = 0
    style.BottomMargin = FOOTER_MARGIN
    style.FooterHeight = round((body_bottom + BODY_BOTTOM_RESERVE - FOOTER_MARGIN) / scale)


def export_pdf(doc, sheet_name, output):
    # Chỉ in sheet này: ẩn các sheet khác (không xoá, để công thức và dropdown không hỏng).
    # Vùng in, dòng lặp, khổ giấy lấy từ file.
    for name in doc.Sheets.ElementNames:
        if name != sheet_name:
            doc.Sheets.getByName(name).IsVisible = False
    doc.storeToURL(Path(output).as_uri(), properties(FilterName="calc_pdf_Export"))


def main(job_file):
    job = json.loads(job_file.read_text(encoding="utf-8"))
    process, desktop = start_office(job_file.parent)
    doc = desktop.loadComponentFromURL(
        Path(job["source"]).as_uri(),
        "_blank",
        0,
        # Không chạy macro, không cập nhật liên kết ngoài
        properties(Hidden=True, MacroExecutionMode=0, UpdateDocMode=0),
    )
    try:
        sheet = doc.Sheets.getByName(job["sheet"])
        fill(doc, sheet, job)
        page_style = doc.StyleFamilies.getByName("PageStyles").getByName(sheet.PageStyle)
        calibrate_sizes(sheet, page_style)
        fix_footer(sheet, page_style)
        export_pdf(doc, job["sheet"], job["output"])
    finally:
        # Đóng đàng hoàng cả khi lỗi: tắt ngang thì soffice để lại file trong /tmp
        doc.close(True)
        desktop.terminate()
        process.wait()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
