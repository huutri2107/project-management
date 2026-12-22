"""Update the drawing register in place. Submission IDs and items are never rewritten."""

from collections import Counter, defaultdict, deque
from dataclasses import replace
from hashlib import sha256
import json
from uuid import uuid4

from fastapi import HTTPException

from app.core.db import Connection
from app.projects.planliste import PlanlisteError, fingerprint, read_drawing_update, submission_key
from app.projects.service import project_not_found
from app.projects.template_sources import remember_sources


def _matches(rows, current, keys, prefix, field):
    """Prefer unique export IDs, then exact codes. Copied rows can have duplicate IDs."""
    by_key = {f"{prefix}:{r['id']}": r["id"] for r in current}
    counts = Counter(keys.get(r.excel_row) for r in rows)
    matches = {}
    for r in rows:
        key = keys.get(r.excel_row)
        if key in by_key and counts[key] == 1:
            matches[r.excel_row] = by_key[key]
    used = set(matches.values())
    remaining = defaultdict(deque)
    for r in current:
        if r["id"] not in used:
            remaining[r[field]].append(r["id"])
    for r in rows:
        choices = remaining[getattr(r, field)]
        if r.excel_row not in matches and choices:
            matches[r.excel_row] = choices.popleft()
    return matches


def _merge_edits(file, current, groups, matched, headings):
    """Keep later app edits for fields left untouched in the exported workbook."""
    warnings = []
    order = sorted([(r["sort_order"], f'd:{r["id"]}') for r in current] +
                   [(r["sort_order"], f's:{r["id"]}') for r in groups])
    if fingerprint([key for _, key in order]) != file.order:
        warnings.append("Rows were added, removed or moved in the app after export. Review the Excel order.")

    def merge(rows, existing, mapping, fields):
        old = {r["id"]: r for r in existing}
        for i, item in enumerate(rows):
            row = item.excel_row
            stamps = file.baseline.get(row, [])
            record = old.get(mapping.get(row))
            if not record or len(stamps) != len(fields):
                continue
            if file.keys.get(row) != ("d:" if len(fields) == 2 else "s:") + str(record["id"]):
                continue
            keep = {}
            for field, stamp in zip(fields, stamps):
                incoming = getattr(item, field)
                if fingerprint(incoming) == stamp:
                    keep[field] = record[field]
                elif incoming != record[field] and fingerprint(record[field]) != stamp:
                    warnings.append(f"Row {row} · {field.replace('_', ' ')} changed in Excel and in the app.")
            rows[i] = replace(item, **keep)

    merge(file.sections, groups, headings, ("name",))
    merge(file.drawings, current, matched, ("drawing_code", "drawing_name"))
    codes = [d.drawing_code for d in file.drawings]
    if len(set(codes)) != len(codes):
        raise HTTPException(409, "Newer app changes conflict with these drawing codes. Review the latest Planliste.")
    # Recompute the group after preserving any heading renamed in the app.
    sections = deque(file.sections)
    name = None
    for i, drawing in enumerate(file.drawings):
        while sections and sections[0].excel_row < drawing.excel_row:
            name = sections.popleft().name
        file.drawings[i] = replace(drawing, section=name)
    return warnings


def _history_matches(conn, pid, file, unknown, unmatched):
    """Match a complete submission/index sequence only when unique on both sides."""
    histories = defaultdict(list)
    for r in conn.execute(
        """SELECT i.drawing_id, s.versand_nr, i.revision_index FROM submissions s
           JOIN submission_items i USING (submission_id)
           WHERE s.project_id=%s AND s.versand_nr<=%s ORDER BY s.versand_nr""", (pid, file.number)
    ):
        if r["drawing_id"] in unmatched:
            histories[r["drawing_id"]].append((r["versand_nr"], r["revision_index"]))
    candidates = defaultdict(list)
    for key, history in histories.items():
        candidates[tuple(history)].append(key)
    counts = Counter(file.history[n] for n in unknown)
    return {n: candidates[h][0] for n in unknown
            if (h := file.history[n]) and counts[h] == 1 and len(candidates[h]) == 1}


def update_register(conn: Connection, pid: str, content: bytes, version=None, choices=None, accept=False, removed=None):
    try:
        file = read_drawing_update(content, pid)
    except PlanlisteError as exc:
        raise HTTPException(422, str(exc)) from None
    project = conn.execute(
        "SELECT created_at FROM projects WHERE project_id=%s FOR NO KEY UPDATE", (pid,)
    ).fetchone()
    if not project:
        raise project_not_found(pid)
    latest = conn.execute(
        """SELECT submission_id, versand_nr, submission_date FROM submissions
           WHERE project_id=%s ORDER BY versand_nr DESC LIMIT 1""", (pid,)
    ).fetchone()
    nr = latest["versand_nr"] if latest else None
    warnings = []
    if file.source:
        if not latest or file.source != submission_key(pid, latest["submission_id"], nr, latest["submission_date"]):
            message = f"Use the latest Planliste Excel from submission #{nr}." if nr else "Check the project history."
            raise HTTPException(409, f"This file is from submission #{file.number}, which is no longer current. {message}")
    elif file.number != nr:
        warnings.append("The submission numbers in Excel differ from the latest project history.")
    drawings, sections, keys = file.drawings, file.sections, file.keys
    current = conn.execute(
        """SELECT d.drawing_id AS id, d.drawing_code, d.drawing_name, d.section, d.sort_order,
                  EXISTS(SELECT 1 FROM submission_items i WHERE i.drawing_id=d.drawing_id) AS sent
           FROM drawings d WHERE d.project_id=%s ORDER BY d.sort_order,d.drawing_id""", (pid,)
    ).fetchall()
    groups = conn.execute(
        """SELECT section_id AS id, name, sort_order FROM drawing_sections
           WHERE project_id=%s ORDER BY sort_order,section_id""", (pid,)
    ).fetchall()
    matched = _matches(drawings, current, keys, "d", "drawing_code")
    headings = _matches(sections, groups, keys, "s", "name")
    if file.source:
        warnings.extend(_merge_edits(file, current, groups, matched, headings))
    previous = {d["id"]: d for d in current}
    unmatched = previous.keys() - set(matched.values())
    unknown = {d.excel_row for d in drawings} - matched.keys()
    # A revision of 0 is a submission too. Only empty histories can default to new.
    auto_new = {row for row in unknown if not file.history[row]}
    review = unknown - auto_new
    by_history = {}
    if nr and nr == file.number and review and unmatched:
        by_history = _history_matches(conn, pid, file, review, unmatched)
        matched.update(by_history)
        unmatched.difference_update(by_history.values())
        review.difference_update(by_history)
    # Recheck the automatic matches when saving, even if the latest submission hasn't changed.
    state = [project, latest, current, groups, by_history]
    token = sha256(content + json.dumps(state, default=str, sort_keys=True).encode()).hexdigest()
    if version is None:
        changes = []
        for d in drawings:
            old = previous.get(matched.get(d.excel_row))
            if not old or (d.drawing_code, d.drawing_name, d.section) != (
                old["drawing_code"], old["drawing_name"], old["section"]
            ):
                changes.append({**vars(d), "previous": old, "auto_new": d.excel_row in auto_new,
                                "matched_by_history": d.excel_row in by_history})
        old_order = [d["id"] for d in current if d["id"] not in unmatched]
        new_order = [matched[d.excel_row] for d in drawings if d.excel_row in matched]
        return {
            "latest": nr, "file_number": file.number, "verified": bool(file.source),
            "warnings": warnings,
            "version": token, "changes": changes, "count": len(drawings),
            "missing": [d for d in current if d["id"] in unmatched],
            "reordered": old_order != new_order,
            "old_sections": [s["name"] for s in groups],
            "sections": [s.name for s in sections],
        }
    if token != version:
        raise HTTPException(409, "The file or drawing register changed. Select the file again to review it.")
    if warnings and not accept:
        raise HTTPException(409, "Review the conflicting changes before applying them.")
    choices = choices or {}
    if not review <= choices.keys() <= (review | auto_new):
        raise HTTPException(422, "Review all unmatched drawings before applying changes.")
    for row, drawing_id in choices.items():
        if row in review and (drawing_id not in unmatched or not previous[drawing_id]["sent"]):
            raise HTTPException(422, f"Row {row} has submission history. Match it to a submitted drawing.")
        if drawing_id is not None:
            if drawing_id not in unmatched:
                raise HTTPException(422, "Choose a different existing drawing for each changed code.")
            matched[row] = drawing_id
            unmatched.remove(drawing_id)
    if any(previous[key]["sent"] for key in unmatched):
        raise HTTPException(422, "Select a replacement for each missing submitted drawing or restore its row in Excel.")
    if unmatched != (removed or set()):
        raise HTTPException(422, "Confirm the exact drawings to remove before applying changes.")

    remember_sources(conn, pid, before_edit=True)
    if unmatched:
        conn.execute("DELETE FROM drawings WHERE project_id=%s AND drawing_id=ANY(%s)", (pid, list(unmatched)))
    _apply(conn, pid, drawings, sections, matched, headings, previous)
    return {"count": len(drawings), "removed": len(unmatched)}


def _apply(conn, pid, drawings, sections, matched, headings, previous):
    sheet = {s.excel_row: ("group", headings.get(s.excel_row), s.name) for s in sections}
    for d in drawings:
        sheet[d.excel_row] = ("drawing", matched.get(d.excel_row), d)
    ordered = [sheet[n] for n in sorted(sheet)]

    group_ids = [key for kind, key, _ in ordered if kind == "group" and key]
    renamed = [matched[d.excel_row] for d in drawings if d.excel_row in matched
               and previous[matched[d.excel_row]]["drawing_code"] != d.drawing_code]
    # Release old codes first so A -> B and B -> A can happen in the same transaction.
    if renamed:
        conn.execute("UPDATE drawings SET drawing_code=%s || drawing_id::text "
                     "WHERE project_id=%s AND drawing_id=ANY(%s)", (uuid4().hex, pid, renamed))
    conn.execute("DELETE FROM drawing_sections WHERE project_id=%s AND NOT (section_id=ANY(%s))",
                 (pid, group_ids))
    group_updates, new_groups, updates, inserts = [], [], [], []
    section = None
    for pos, (kind, key, value) in enumerate(ordered, 1):
        if kind == "group":
            section = value
            if key:
                group_updates.append((value, pos, pid, key))
            else:
                new_groups.append((pid, value, pos))
            continue
        code, name = value.drawing_code, value.drawing_name
        if key:
            updates.append((code, name, section, pos, pid, key))
        else:
            inserts.append((pid, code, name, section, pos))
    with conn.cursor() as cur:
        cur.executemany("UPDATE drawing_sections SET name=%s, sort_order=%s WHERE project_id=%s AND section_id=%s",
                        group_updates)
        cur.executemany("INSERT INTO drawing_sections (project_id,name,sort_order) VALUES (%s,%s,%s)", new_groups)
        cur.executemany("UPDATE drawings SET drawing_code=%s, drawing_name=%s, section=%s, sort_order=%s "
                        "WHERE project_id=%s AND drawing_id=%s", updates)
        cur.executemany("INSERT INTO drawings (project_id,drawing_code,drawing_name,section,sort_order) "
                        "VALUES (%s,%s,%s,%s,%s)", inserts)
