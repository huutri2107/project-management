"""Tạo file Planliste nhỏ cho test, cùng bố cục với sheet DOCUMENTLIST thật."""

from io import BytesIO

from openpyxl import Workbook

PROJECT_ID = "TEST_P1"

# 2 dòng nhóm, 2 bản vẽ, 1 dòng chữ không có mã, 2 lần gửi (lần 2 không có bản vẽ), dòng công thức đếm
BASE_CELLS: dict[str, object] = {
    "B2": PROJECT_ID,
    "B3": "Dự án test",
    "A12": "Ed. Test AG",
    "A30": "R(1)01.1",
    "A32": "Bản vẽ 1",
    "C32": "CODE-1",
    "A33": "Ghi chú không có mã",
    "A34": "R(1)01.2",
    "A35": "Bản vẽ 2",
    "C35": "CODE-2",
    "C40": "=COUNTA(C29:C39)",
    "G6": 1, "G7": 6, "G8": 3, "G9": 26, "G15": "V", "G16": "S", "G17": "M", "G32": 0,
    "H6": 2, "H7": 16, "H8": 3, "H9": 26, "H15": "P", "H16": "H", "H17": "W",
}


def planliste_bytes(changes: dict[str, object] | None = None, sheet_name: str = "DOCUMENTLIST") -> bytes:
    """`changes` ghi đè các ô của BASE_CELLS; giá trị None là xoá ô."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name
    for cell, value in (BASE_CELLS | (changes or {})).items():
        if value is not None:
            sheet[cell] = value
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
