"""Fill a clean copy of the GHA template with LibreOffice's system Python."""

import json
import sys
from pathlib import Path

import uno

# The worker runs with -I, so load helpers only from this application directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_planliste import properties, start_office

FIRST_ROW = 5
TEMPLATE_ROWS = 5
ROWS_PER_PAGE = 17


def fill_bill(doc, job):
    sheet = doc.Sheets.getByName("GHA")
    rows = job["rows"]
    count = len(rows)
    last = FIRST_ROW + count - 1
    total = last + 1
    pages = (count + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    page_ends = [FIRST_ROW - 1 + round(i * count / pages) for i in range(1, pages + 1)]
    cell = sheet.getCellRangeByName
    doc.lockControllers()
    doc.enableAutomaticCalculation(False)
    cell("E1").String = "Datum: " + job["date"]
    header = cell("A2")
    header.String = f"Projekt: {job['project']}\nMehrkostenstelle: {job['charge']}"
    cursor = header.createTextCursor()
    cursor.gotoEnd(False)
    cursor.goLeft(len(header.String.split("\n", 1)[1]), True)
    cursor.CharHeight = 9
    if len(job["charge"]) > 65:
        sheet.Rows[1].Height += 440 * (len(job["charge"]) // 65)

    cell("E5:E9").merge(False)
    if count > TEMPLATE_ROWS:
        sheet.Rows.insertByIndex(8, count - TEMPLATE_ROWS)
    elif count < TEMPLATE_ROWS:
        sheet.Rows.removeByIndex(last, TEMPLATE_ROWS - count)
    body = cell(f"A5:H{last}")
    body.Rows.Height = 635
    body.setDataArray(tuple(
        (float(i), worker, float(day), task, description, hours, float(job["rate"]), "")
        for i, (worker, day, task, description, hours) in enumerate(rows, 1)
    ))
    cell(f"H5:H{last}").setFormulaArray(tuple((f"=F{r}*G{r}",) for r in range(5, total)))
    cell(f"F{total}").Formula = f"=SUM(F5:F{last})"
    cell(f"H{total}").Formula = f"=SUM(H5:H{last})"
    label = cell(f"E{total}")
    label.CharFontName = "Arial"
    label.String = "Σ Std. Bew."
    locale = uno.createUnoStruct("com.sun.star.lang.Locale", "en", "US", "")
    date_format = 'DD"."MM"."YYYY'
    key = doc.NumberFormats.queryKey(date_format, locale, False)
    if key == -1:
        key = doc.NumberFormats.addNew(date_format, locale)
    cell(f"C5:C{last}").NumberFormat = key
    cell(f"D5:D{last}").IsTextWrapped = True
    cell(f"D5:D{last}").CharFontName = "Arial"
    cell(f"D5:D{last}").CharHeight = 8

    # Keep a shared Ergebnis as a single field, but preserve different row descriptions.
    descriptions = {row[3] for row in rows if row[3]}
    if len(descriptions) <= 1:
        result = cell(f"E5:E{last}")
        result.clearContents(4)
        start = FIRST_ROW
        for end in ([last] if descriptions else page_ends):
            if end > start:
                cell(f"E{start}:E{end}").merge(True)
            cell(f"E{start}:E{end}").BottomBorder = cell("A5").BottomBorder
            start = end + 1
        text = next(iter(descriptions), "")
        cell("E5").String = text
        lines = sum(1 + len(line) // 39 for line in text.splitlines())
        if lines * 390 > count * 635:
            body.Rows.Height = round(lines * 390 / count) + 100
    for index, (worker, _, task, description, _) in enumerate(rows, FIRST_ROW - 1):
        if len(worker) > 16 or len(task) > 45 or (len(descriptions) > 1 and description):
            row = sheet.Rows[index]
            previous = row.Height
            row.OptimalHeight = True
            row.Height = max(previous, row.Height)

    sheet.setPrintAreas((cell(f"A1:H{total + 8}").RangeAddress,))
    sheet.setTitleRows(cell("A1:H4").RangeAddress)
    sheet.setPrintTitleRows(True)
    style = doc.StyleFamilies["PageStyles"][sheet.PageStyle]
    style.ScaleToPagesX = 1
    style.ScaleToPagesY = 0
    # Leave room on the last page for totals and the signature block.
    for page_end in page_ends[:-1]:
        sheet.Rows[page_end].IsStartOfNewPage = True
        cell(f"B{page_end}").BottomBorder = cell(f"A{page_end}").BottomBorder
    doc.enableAutomaticCalculation(True)
    doc.calculateAll()
    doc.unlockControllers()


def main(job_file):
    job = json.loads(job_file.read_text(encoding="utf-8"))
    work = job_file.parent
    process, desktop = start_office(work)
    doc = desktop.loadComponentFromURL(
        Path(job["source"]).as_uri(), "_blank", 0,
        properties(Hidden=True, AsTemplate=True, MacroExecutionMode=0, UpdateDocMode=0),
    )
    try:
        fill_bill(doc, job)
        if job["format"] in ("xls", "zip"):
            doc.storeToURL((work / "bill.xls").as_uri(), properties(FilterName="MS Excel 97"))
        if job["format"] in ("pdf", "zip"):
            doc.storeToURL((work / "bill.pdf").as_uri(), properties(FilterName="calc_pdf_Export"))
    finally:
        doc.close(True)
        desktop.terminate()
        process.wait()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
