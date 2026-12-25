"""Render a submission using its original Teams template and highlight new values."""

import re
from html import escape

DRAWING_FIELDS = ("drawing_codes", "drawing_list", "indexes", "drawing_list_with_index")
_TOKEN = re.compile(r"\{([a-z_]+)\}")


# Split the template before substitution so separators and line breaks inside
# notes, drawing names or paths are never interpreted as template syntax.
_FIELD_SEPARATOR = re.compile(r"(\s*[·•|;,]\s*|\s+[-–—/]\s+)")


def _render_line(line: str, values: dict[str, str]) -> str | None:
    fields = _TOKEN.findall(line)
    if not fields or all(values[field] for field in fields):
        return _TOKEN.sub(lambda match: values[match[1]], line)
    if not any(values[field] for field in fields):
        return None

    parts = _FIELD_SEPARATOR.split(line)
    kept = []
    for i in range(0, len(parts), 2):
        section = parts[i]
        names = _TOKEN.findall(section)
        if names and not any(values[name] for name in names):
            continue
        if kept:
            kept.append(parts[i - 1])
        kept.append(_TOKEN.sub(lambda match: values[match[1]], section))
    return "".join(kept).strip()


def snapshot(template: str, submission: dict, mentions: str = "", everyone: str = "") -> dict:
    values = {
        "number": f"{submission['versand_nr']:03d}",
        "project": submission["project_id"],
        "date": submission["submission_date"].strftime("%d %b %Y"),
        "subject": submission["subject"] or "",
        "teams": submission["team_name"] or "",
        "mentions": mentions,
        "everyone": everyone,
        "drawings": str(submission["drawing_count"]),
        "status": submission["status"],
        "note": submission.get("note") or "",
        "extra_charge_id": submission.get("extra_charge_id") or "",
    }
    for name, value in values.items():
        if value.strip() in ("", "--", "—"):
            values[name] = ""
    fields = set(_TOKEN.findall(template))
    drawings = {}
    for i, drawing in enumerate(submission.get("drawings", [])):
        drawings[str(drawing.get("drawing_id", i))] = {
            "code": drawing["drawing_code"],
            "name": " ".join((drawing.get("drawing_name") or "").splitlines())
                    if fields.intersection(("drawing_list", "drawing_list_with_index")) else "",
            "index": str(drawing.get("revision_index", "")),
        }
    # Keep only template fields. Notes and extra charge IDs require explicit opt-in.
    notes = {str(i): text for i, text in enumerate(submission.get("extra_notes") or [], 1)
             if text and text.strip() not in ("", "--", "—")} if "note" in fields else {}
    return {"template": template, "values": {k: v for k, v in values.items() if k in fields}, "extra_notes": notes,
            "drawings": drawings}


def _drawing(item: dict, old: dict | None, field: str, mark) -> str:
    fields = ["code"]
    if field in ("drawing_list", "drawing_list_with_index") and item["name"]:
        fields.append("name")
    if field in ("indexes", "drawing_list_with_index"):
        fields.append("index")
    def value(key: str) -> str:
        return ("Index " if key == "index" else "") + item[key]
    if old is None:
        return mark(" · ".join(value(k) for k in fields), True)
    return " · ".join(mark(value(k), item[k] != old[k]) for k in fields)


def message_parts(current: dict, previous: dict | None = None) -> list[dict]:
    """Build plain segments first. Never parse HTML or placeholders from user values."""
    template = current["template"]
    values = current["values"]
    old = previous or current
    before, after = old["drawings"], current["drawings"]
    spans = []

    def mark(text: str, changed: bool, field: str = "") -> str:
        if not text:
            return ""
        spans.append({"text": text, "changed": changed, "field": field})
        # NUL cannot occur in PostgreSQL text. Substitutions stay opaque until
        # empty template lines and adjacent separators have been removed.
        return f"\0{len(spans) - 1}\0"

    tokens = {key: mark(value, old["values"].get(key) != value, key) for key, value in values.items()}
    prior_notes = old.get("extra_notes", {})
    notes = current.get("extra_notes", {})
    if notes:
        rows = [tokens["note"]] if tokens["note"] else []
        # Compare stable slots, but number only visible notes.
        for number, slot in enumerate(sorted(notes, key=int), 1):
            text = notes[slot]
            rows.append(mark(f"Note {number}: {text}", prior_notes.get(slot) != text, "note"))
        tokens["note"] = "\n".join(rows)
    drawing_fields = [key for key in _TOKEN.findall(template) if key in DRAWING_FIELDS]
    for field in set(drawing_fields):
        tokens[field] = "\n".join(_drawing(item, before.get(key), field, mark) for key, item in after.items())
    # Normalize older templates too. Keep the names inline, and tags on their own line.
    if tokens.get("teams"):
        template = re.sub(r"(?im)^([ \t]*Assigned teams:)[ \t]*(?:\r?\n[ \t]*)?(?=\{teams\})", r"\1 ", template)
    if tokens.get("mentions") and not tokens.get("everyone"):
        template = re.sub(r"(\{teams\})[ \t]*(?:[·•|;,–—/-][ \t]*)?(?=\{mentions\})", r"\1\n", template)
    lines = [_render_line(line, tokens) for line in template.splitlines()]
    body = "\n".join(line for line in lines if line is not None).strip()
    result = []
    for i, part in enumerate(re.split(r"\0(\d+)\0", body)):
        if part:
            result.append(spans[int(part)] if i % 2 else {"text": part, "changed": False, "field": ""})

    def append_change(text: str, prefix: str = "") -> None:
        if prefix:
            result.append({"text": ("\n" if result else "") + prefix, "changed": False, "field": ""})
        result.append({"text": ("\n" if result and not prefix else "") + text, "changed": True, "field": ""})

    if previous:
        for number, slot in enumerate(sorted(prior_notes, key=int), 1):
            if slot not in notes:
                append_change(f"Previous Note {number} removed")
        # A removed value has no new location to highlight. Never quote deleted notes.
        labels = {"note": "Note", "subject": "Subject", "teams": "Assigned teams",
                  "extra_charge_id": "ID Extra charges"}
        for field, label in labels.items():
            if old["values"].get(field) and not values.get(field):
                append_change(f"{label} removed")
        if drawing_fields or "drawings" in values:
            for key, item in before.items():
                if key not in after:
                    append_change(f"Removed drawing: {item['code']}")
            if not drawing_fields:
                for key, item in after.items():
                    if key not in before:
                        append_change(f"Added drawing: {item['code']} · Index {item['index']}")
        for key, item in after.items():
            prior = before.get(key)
            if not prior:
                continue
            if (drawing_fields or "drawings" in values) and prior["index"] != item["index"]:
                if not {"indexes", "drawing_list_with_index"}.intersection(drawing_fields):
                    append_change(f"Index {item['index']}", f"{item['code']} · ")
    return result


def plain(parts: list[dict]) -> str:
    return "".join(part["text"] for part in parts).strip()


def render(template: str, submission: dict, mentions: str = "", everyone: str = "") -> str:
    return plain(message_parts(snapshot(template, submission, mentions, everyone)))


def updated(previous: dict | None, current: dict) -> list[dict] | None:
    if not previous:
        return None
    parts = message_parts(current, previous)
    if not any(p["changed"] for p in parts):
        return []
    # Keep the suffix out of the saved subject and out of the comparison.
    suffix = f"#Update {previous.get('update_number', 0) + 1:02d} !!!"
    for i, part in enumerate(parts):
        if part["field"] == "subject":
            # Leave one blank line before the date, including in the HTML workflow.
            following = parts[i + 1:]
            next_field = next((p["field"] for p in following if p["field"]), None)
            if next_field == "date" and following[0]["text"].count("\n") == 1:
                suffix += "\n"
            parts.insert(i + 1, {"text": "\n" + suffix, "field": "update", "changed": True})
            break
    else:
        parts.append({"text": "\nSubject: " + suffix, "field": "", "changed": True})
    return parts


def everyone_html(parts: list[dict], people: list, conversation_id: str) -> tuple[str, list[dict]]:
    tags, mentions = {}, []
    for field in ("mentions", "everyone"):
        if not any(p["field"] == field for p in parts):
            continue
        labels = []
        if field == "mentions":
            recipients = [(p.name, {"user": {"id": p.user_id, "displayName": p.name,
                                             "userIdentityType": "aadUser"}}) for p in people]
        else:
            recipients = [("Everyone", {"conversation": {"id": conversation_id, "displayName": "Everyone",
                                                           "conversationIdentityType": "chat"}})]
        for name, identity in recipients:
            index = len(mentions)
            mentions.append({"id": index, "mentionText": name, "mentioned": identity})
            labels.append(f'<at id="{index}">{escape(name)}</at>')
        tags[field] = " ".join(labels)
    html = []
    for part in parts:
        text = tags.get(part["field"], escape(part["text"]))
        if part["changed"]:
            text = "\n".join(f'<span style="color: red">{line}</span>' if line else ""
                             for line in text.split("\n"))
        html.append(text)
    title, *lines = "".join(html).split("\n")
    return "<br>".join([f"<strong>{title}</strong>", *lines]), mentions
