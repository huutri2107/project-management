"""Move whole DOCUMENTLIST rows while preserving the original Excel package.

Saving through a generic worksheet writer drops Excel's x14 validations and
some embedded objects. Patch only the affected XML parts, never the source.
"""

from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass
from io import BytesIO
from posixpath import dirname, join, normpath
from xml.etree import ElementTree as ET
from xml.parsers import expat
from zipfile import ZipFile

from openpyxl.formula.translate import Translator
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string, get_column_letter

from app.projects import FIRST_DRAWING_ROW, FIRST_SECTION_ROW, FIRST_SEND_COLUMN, LAST_SEND_COLUMN, SHEET_NAME
from app.projects.planliste import EDIT_MARKER, fingerprint, read_planliste

from .planliste_refs import References

HEADER = (6, 7, 8, 9, 15, 16, 17)


def _xml(data: bytes) -> ET.Element:
    # Preserve literal namespace prefixes, including those named by mc:Ignorable.
    tree = ET.TreeBuilder()
    parser = expat.ParserCreate()
    parser.StartElementHandler = tree.start
    parser.EndElementHandler = tree.end
    parser.CharacterDataHandler = tree.data

    def reject_dtd(*_args):
        raise ValueError("Unexpected DTD in Excel document")

    parser.StartDoctypeDeclHandler = reject_dtd
    parser.Parse(data, True)
    return tree.close()


@dataclass
class Line:
    data: dict
    source: int | None
    style: int | None


def _layout(content, sections, drawings, send_count):
    original = read_planliste(content)
    # Older imports exposed hidden headings. The spacer pass already keeps
    # these original rows, so don't add a second visible copy.
    sections = [s for s in sections if not (
        s["name"] == s["template_name"] and s["name"] in original.hidden_only_titles
    )]
    boundary = max(LAST_SEND_COLUMN, FIRST_SEND_COLUMN + len(original.sends) - 1)
    extra = max(0, FIRST_SEND_COLUMN + send_count - 1 - boundary)
    codes = {d.drawing_code: d.excel_row for d in original.drawings}
    groups = defaultdict(deque)
    for section in original.sections:
        groups[section.name].append(section.excel_row)
    slots = set(codes.values()) | {s.excel_row for s in original.sections}
    first = min(slots, default=FIRST_SECTION_ROW)
    last = max(slots, default=first - 1)
    desired = sorted(
        [*sections, *drawings],
        key=lambda d: (d["sort_order"], "drawing_code" in d, d.get("drawing_id", d.get("section_id"))),
    )
    lines = []
    for item in desired:
        if "drawing_code" in item:
            source = codes.get(item["template_code"])
        else:
            queue = groups[item["template_name"]]
            source = queue.popleft() if queue else None
        lines.append(Line(item, source, source))

    # New lines borrow styles and formulas, never the neighbor's manual notes.
    for sequence in (lines, reversed(lines)):
        nearest = {}
        for line in sequence:
            kind = "drawing_code" in line.data
            if line.source is not None:
                nearest[kind] = line.source
            elif line.style is None:
                line.style = nearest.get(kind)

    # Retain spacers, hidden lines and company-only rows between the app's rows.
    result = {}
    mapping = {}
    kept = {line.source for line in lines if line.source is not None}
    old = new = first

    def advance():
        nonlocal old, new
        while old <= last and old not in kept:
            if old not in slots:
                mapping[old] = new
                new += 1
            old += 1

    for line in lines:
        if line.source is not None or ("drawing_code" in line.data and new < FIRST_DRAWING_ROW):
            advance()
        if "drawing_code" in line.data:
            new = max(new, FIRST_DRAWING_ROW)
        if line.source is not None:
            mapping[line.source] = new
            old += 1
        result[new] = line
        new += 1
    advance()
    return result, References(mapping, last, new - last - 1, extra, boundary), slots


def _value(cell, value):
    for child in list(cell):
        if child.tag in ("f", "v", "is"):
            cell.remove(child)
    cell.attrib.pop("t", None)
    if isinstance(value, str):
        cell.set("t", "inlineStr")
        ET.SubElement(ET.SubElement(cell, "is"), "t", {"xml:space": "preserve"}).text = value
    elif value is not None:
        ET.SubElement(cell, "v").text = str(value)


def _shared_formulas(root):
    # Expand before moving, dropping or duplicating a shared formula master.
    masters = {}
    for cell in root.iter("c"):
        f = cell.find("f")
        if f is None or f.get("t") != "shared":
            continue
        index = f.attrib["si"]
        if f.text:
            masters[index] = Translator("=" + f.text, origin=cell.attrib["r"])
        else:
            f.text = masters[index].translate_formula(cell.attrib["r"])[1:]
        f.attrib.clear()


def _patch_row(row, source, target, line, values, refs, highlight, red_column, red_style):
    row.set("r", str(target))
    row.attrib.pop("spans", None)
    cells = {}
    inserted = line is not None and line.source is None
    for cell in row.findall("c"):
        col = column_index_from_string(coordinate_from_string(cell.attrib["r"])[0])
        dest = refs.col(col)
        cells[dest] = cell
        f = cell.find("f")
        if inserted and col > refs.boundary and f is not None:
            if not refs.derives_from_drawing(f.text or "", source):
                f = None  # Clear below, just like company notes on a new row.
        if f is not None:
            if f.text:
                f.text = refs.formula(f.text, origin=source, target=target)
            if "ref" in f.attrib:
                if f.get("ref") == cell.get("r"):
                    f.set("ref", f"{get_column_letter(dest)}{target}")
                else:
                    f.set("ref", refs.reference(f.attrib["ref"]))
            for cache in cell.findall("v"):
                cell.remove(cache)
        elif inserted and col != 6:
            _value(cell, None)
        if col == refs.boundary and refs.extra:
            for n in range(col, dest):
                cells[n] = ET.Element("c", {"s": cells.get(col - 1, cell).get("s", "0")})
    if target in HEADER or line is not None:
        for col in range(FIRST_SEND_COLUMN, refs.boundary + refs.extra + 1):
            if col in cells:
                _value(cells[col], None)
    if line is not None:
        data = line.data
        if inserted:
            row.attrib.pop("hidden", None)
        if "drawing_code" in data:
            values[1] = data["drawing_name"]
            values[3] = data["drawing_code"]
            index = cells.setdefault(4, ET.Element("c"))
            if index.find("f") is None:
                _value(index, None)
                end = get_column_letter(refs.boundary + refs.extra)
                span = f"$G{target}:${end}{target}"
                ET.SubElement(index, "f").text = f'IFERROR(LOOKUP(2,1/({span}<>""),{span}),"")'
            if 6 not in cells or not len(cells[6]):
                values[6] = "A0"
            if highlight:
                for col in (1, 2, 3):
                    cell = cells.setdefault(col, ET.Element("c"))
                    cell.set("s", highlight(cell.get("s", "0")))
        else:
            values[1] = data["name"]
    for col, value in values.items():
        _value(cells.setdefault(col, ET.Element("c")), value)
    if red_column is not None and red_style is not None and target >= 6:
        # Keep the source template's structure intact: only recolor populated
        # cells in the chosen send column. In particular, do not create cells
        # inside merged title rows or alter blank template cells.
        cell = cells.get(red_column)
        if cell is not None and any(cell.find(tag) is not None for tag in ("v", "is", "f")):
            cell.set("s", red_style(cell.get("s", "0")))
    other = [node for node in row if node.tag != "c"]
    row[:] = []
    for col, cell in sorted(cells.items()):
        cell.set("r", f"{get_column_letter(col)}{target}")
        row.append(cell)
    row.extend(other)


def _yellow_style(styles):
    fills = styles.find("fills")
    formats = styles.find("cellXfs")
    fill_id = str(len(fills))
    pattern = ET.SubElement(ET.SubElement(fills, "fill"), "patternFill", patternType="solid")
    ET.SubElement(pattern, "fgColor", rgb="FFFFFF00")
    fills.set("count", str(len(fills)))
    cache = {}

    def highlight(old):
        if old not in cache:
            fmt = deepcopy(formats[int(old)])
            fmt.set("fillId", fill_id)
            fmt.set("applyFill", "1")
            cache[old] = str(len(formats))
            formats.append(fmt)
            formats.set("count", str(len(formats)))
        return cache[old]

    return highlight


def _red_font_style(styles):
    """Clone a cell style and its font, changing only the font color to red."""
    fonts = styles.find("fonts")
    formats = styles.find("cellXfs")
    font_cache = {}
    style_cache = {}

    def mark(old):
        if old not in style_cache:
            fmt = deepcopy(formats[int(old)])
            font_id = int(fmt.get("fontId", "0"))
            if font_id not in font_cache:
                font = deepcopy(fonts[font_id])
                color = font.find("color")
                if color is None:
                    index = next(
                        (i for i, child in enumerate(font) if child.tag in ("sz", "u", "vertAlign", "scheme")),
                        len(font),
                    )
                    color = ET.Element("color")
                    font.insert(index, color)
                color.attrib.clear()
                color.set("rgb", "FFFF0000")
                font_cache[font_id] = len(fonts)
                fonts.append(font)
                fonts.set("count", str(len(fonts)))
            fmt.set("fontId", str(font_cache[font_id]))
            fmt.set("applyFont", "1")
            style_cache[old] = str(len(formats))
            formats.append(fmt)
            formats.set("count", str(len(formats)))
        return style_cache[old]

    return mark


def _metadata(root, refs):
    """Move print layout, validation (including x14), links and conditional formats."""
    for elem in root.iter():
        for attr in ("ref", "sqref", "activeCell", "topLeftCell"):
            if attr in elem.attrib and elem.tag != "f":
                elem.set(attr, " ".join(refs.reference(value) for value in elem.get(attr).split()))
        if elem.tag == "xm:sqref" and elem.text:
            elem.text = " ".join(refs.reference(value) for value in elem.text.split())
        if elem.tag in ("formula", "formula1", "formula2", "xm:f") and elem.text:
            elem.text = refs.formula(elem.text)
    for brk in root.findall("rowBreaks/brk"):
        brk.set("id", str(refs.row(int(brk.attrib["id"]))))
    for col in root.findall("cols/col"):
        start, end = int(col.attrib["min"]), int(col.attrib["max"])
        if start > refs.boundary:
            col.set("min", str(refs.col(start)))
        col.set("max", str(refs.col(end)))


def _related_parts(archive, parts, path, refs, deleted):
    rels = join(dirname(path), "_rels", path.split("/")[-1] + ".rels")
    if rels not in archive.namelist():
        return
    for rel in _xml(archive.read(rels)):
        name = normpath(join(dirname(path), rel.attrib["Target"])).lstrip("/")
        kind = rel.attrib["Type"].split("/")[-1]
        if kind not in ("comments", "vmlDrawing", "drawing", "table", "threadedComment"):
            continue
        root = _xml(archive.read(name))
        if kind == "vmlDrawing":
            for shape in list(root):
                client = shape.find("x:ClientData")
                if client is None:
                    continue
                row, col = client.find("x:Row"), client.find("x:Column")
                if row is not None and int(row.text) + 1 in deleted:
                    root.remove(shape)
                    continue
                if row is not None:
                    row.text = str(refs.row(int(row.text) + 1) - 1)
                if col is not None:
                    col.text = str(refs.col(int(col.text) + 1) - 1)
        elif kind == "drawing":
            for node in root.iter():
                if node.tag in ("xdr:row", "row") and node.text:
                    node.text = str(refs.row(int(node.text) + 1) - 1)
                elif node.tag in ("xdr:col", "col") and node.text:
                    node.text = str(refs.col(int(node.text) + 1) - 1)
        else:
            for parent in root.iter():
                for child in list(parent):
                    if child.tag in ("comment", "ThreadedComment") and "ref" in child.attrib:
                        if coordinate_from_string(child.attrib["ref"])[1] in deleted:
                            parent.remove(child)
            _metadata(root, refs)
        parts[name] = root


def _package(archive, parts, refs):
    book = parts["xl/workbook.xml"]
    for name in book.iter("definedName"):
        if name.text:
            name.text = refs.formula(name.text, local=False)
    calc = book.find("calcPr")
    if calc is not None:
        calc.set("fullCalcOnLoad", "1")
    # The old chain contains stale cell addresses. Excel builds a fresh one on open.
    for key, attr in (("[Content_Types].xml", "PartName"), ("xl/_rels/workbook.xml.rels", "Target")):
        root = parts[key]
        for entry in list(root):
            if entry.get(attr, "").endswith("calcChain.xml"):
                root.remove(entry)
    output = BytesIO()
    with ZipFile(output, "w") as result:
        for info in archive.infolist():
            path = info.filename
            if path == "xl/calcChain.xml":
                continue
            if path in parts:
                data = ET.tostring(parts[path], encoding="utf-8", xml_declaration=True)
            else:
                data = archive.read(path)
            result.writestr(info, data)
    macro = any("macroEnabled.main" in t.get("ContentType", "") for t in parts["[Content_Types].xml"])
    return ("xlsm" if macro else "xlsx"), output.getvalue()


def _edit_column(root, body, lines, boundary, source_key, nr):
    """Keep identities and the export baseline outside all company data and print areas."""
    last = max((column_index_from_string(coordinate_from_string(c.get("r"))[0])
                for c in body.iter("c") if len(c)), default=0)
    column = max(last, boundary) + 1
    if column > 16384:
        return  # A full-width sheet still exports and uses ordinary code matching.
    letter = get_column_letter(column)
    cols = root.find("cols")
    if cols is None:
        cols = ET.Element("cols")
        root.insert(list(root).index(body), cols)
    # Excel can have a default width spanning all unused columns. Split that range.
    for col in list(cols):
        start, end = int(col.get("min")), int(col.get("max"))
        if start <= column <= end:
            if end > column:
                tail = deepcopy(col)
                tail.set("min", str(column + 1))
                cols.append(tail)
            if start < column:
                col.set("max", str(column - 1))
            else:
                cols.remove(col)
    ET.SubElement(cols, "col", min=str(column), max=str(column), hidden="1", width="12", customWidth="1")
    cols[:] = sorted(cols, key=lambda c: int(c.get("min")))
    identities = {
        n: (f'd:{line.data["drawing_id"]}' if "drawing_id" in line.data else f's:{line.data["section_id"]}')
        for n, line in lines.items()
    }
    order = fingerprint(list(identities.values()))
    for row in body.findall("row"):
        n = int(row.get("r"))
        if n == 6:
            value = EDIT_MARKER
        elif n == 7 and source_key:
            value = f"PM2:{nr}:{source_key}:{order}"
        elif n in lines:
            item = lines[n].data
            value = identities[n]
            if source_key:
                fields = ("drawing_code", "drawing_name") if "drawing_id" in item else ("name",)
                value += "".join("|" + fingerprint(item[field]) for field in fields)
        else:
            continue
        ref = f"{letter}{n}"
        cell = row.find(f"c[@r='{ref}']")
        if cell is None:
            cell = ET.Element("c", r=ref)
            index = next((i for i, c in enumerate(row) if c.tag != "c" or
                          column_index_from_string(coordinate_from_string(c.get("r"))[0]) > column), len(row))
            row.insert(index, cell)
        _value(cell, value)
    dimension = root.find("dimension")
    if dimension is not None:
        end, bottom = coordinate_from_string(dimension.get("ref").split(":")[-1])
        right = get_column_letter(max(column, column_index_from_string(end)))
        dimension.set("ref", f"A1:{right}{max(bottom, max(lines, default=6))}")


def build_workbook(content, sections, drawings, sends, items, send_cells, yellow_codes=(), red_send_nr=None,
                   *, edit=False, source_key=None):
    """Use the same row mapping for the project, monthly and per-submission exports."""
    count = max((s["versand_nr"] for s in sends), default=0)
    lines, refs, slots = _layout(content, sections, drawings, count)
    drawing_rows = {
        line.data["drawing_code"]: row for row, line in lines.items() if "drawing_code" in line.data
    }
    values = defaultdict(dict)
    for row, col, value in send_cells(sends, items, drawing_rows):
        values[row][col] = value
    with ZipFile(BytesIO(content)) as archive:
        parts = {path: _xml(archive.read(path)) for path in (
            "[Content_Types].xml", "xl/workbook.xml", "xl/_rels/workbook.xml.rels",
        )}
        targets = {rel.get("Id"): rel.get("Target") for rel in parts["xl/_rels/workbook.xml.rels"]}
        for tab in parts["xl/workbook.xml"].iter("sheet"):
            path = normpath(join("xl", targets[tab.attrib["r:id"]])).lstrip("/")
            if tab.get("name") == SHEET_NAME:
                main = path
            elif path.startswith("xl/worksheets/"):
                raw = archive.read(path)
                if SHEET_NAME.encode() in raw.upper():
                    other = _xml(raw)
                    for formula in other.iter("f"):
                        formula.text = refs.formula(formula.text, local=False)
                    parts[path] = other
        root = parts[main] = _xml(archive.read(main))
        _shared_formulas(root)
        _metadata(root, refs)
        _related_parts(archive, parts, main, refs, slots - refs.rows.keys())
        highlight = None
        red_style = None
        red_column = FIRST_SEND_COLUMN + red_send_nr - 1 if red_send_nr is not None else None
        if yellow_codes or red_column is not None:
            parts["xl/styles.xml"] = _xml(archive.read("xl/styles.xml"))
        if yellow_codes:
            highlight = _yellow_style(parts["xl/styles.xml"])
        if red_column is not None:
            red_style = _red_font_style(parts["xl/styles.xml"])
        body = root.find("sheetData")
        source_rows = {int(row.attrib["r"]): row for row in body.findall("row")}
        # Make all copies before updating any source cells.
        output_rows = {refs.row(r): (r, row) for r, row in source_rows.items() if r not in slots}
        for target, line in lines.items():
            if line.style is None:
                row = ET.Element("row")
            else:
                row = source_rows[line.style]
                if line.source is None:
                    row = deepcopy(row)
            output_rows[target] = (line.style or target, row)
        for target in values:
            output_rows.setdefault(target, (target, ET.Element("row")))
        body[:] = []
        for target, (source, row) in sorted(output_rows.items()):
            line = lines.get(target)
            yellow = highlight if line and line.data.get("drawing_code") in yellow_codes else None
            _patch_row(row, source, target, line, values[target], refs, yellow, red_column, red_style)
            body.append(row)
        if edit or source_key:
            _edit_column(root, body, lines, refs.boundary + refs.extra, source_key, count)
        return _package(archive, parts, refs)
