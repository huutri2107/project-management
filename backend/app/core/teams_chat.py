"""A private Teams Workflows destination for one project in one account."""

import json
import logging
import re
from datetime import datetime, timezone
from html import escape
from http.client import HTTPSConnection
from typing import Literal, NamedTuple
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr, field_validator

from app.core import teams_updates
from app.core.teams_updates import DRAWING_FIELDS, render
from app.core.accounts import SignedIn
from app.core.db import Connection, DatabaseUnavailable, DbConnection, DbId, connect

router = APIRouter(tags=["Teams"])
logger = logging.getLogger("uvicorn.error")
ProjectKey = tuple[UUID, str, datetime]
_MATCH = "user_id=%s AND project_id=%s AND project_created_at=%s"


class ConnectChat(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    webhook: SecretStr = Field(max_length=4096)


class Chat(BaseModel):
    chat_id: UUID
    chat_name: str
    last_attempt: datetime | None
    accepted: bool | None


def project_key(conn: Connection, owner: UUID, project_id: str) -> ProjectKey:
    # Re-importing a deleted project with the same code must not inherit its chat.
    row = conn.execute("SELECT created_at FROM projects WHERE project_id=%s", (project_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"Project {project_id} was not found.")
    return owner, project_id, row["created_at"]


def webhook_error(url: str) -> str | None:
    if not url.isascii() or re.search(r"[\x00-\x20\x7f\\#]", url):
        return "Use Copy webhook link in Teams Workflows and paste the URL without formatting."
    try:
        parts = urlsplit(url)
    except ValueError:
        return "Invalid URL. Use Copy webhook link in Teams Workflows."
    # Power Platform can split the environment prefix across two DNS labels.
    if parts.scheme != "https" or not re.fullmatch(
        r"(?:[a-z0-9-]{1,63}\.){1,2}environment\.api\.powerplatform\.com(?::443)?", parts.netloc.lower()
    ):
        return "Use the HTTPS link from Copy webhook link in Teams Workflows, not the group chat address."
    if not re.fullmatch(
        r"/powerautomate/automations/direct/(?:cu/\d+/)?workflows/[a-fA-F0-9-]{32,36}"
        r"/triggers/[a-zA-Z0-9_-]+/paths/invoke", parts.path
    ):
        return "Unrecognized workflow path. Copy the full webhook link from Teams Workflows."
    if not parse_qs(parts.query).get("sig"):
        return "Missing webhook signature. Copy the entire link from Teams Workflows, including the end."
    return None


@router.get("/projects/{project_id}/teams-chat")
def get_chat(project_id: str, user: SignedIn, conn: DbConnection) -> Chat | None:
    key = project_key(conn, user.user_id, project_id)
    with connect(accounts=True) as db:
        row = db.execute(
            f"SELECT chat_id, chat_name, last_attempt, accepted FROM pm_auth.project_chats WHERE {_MATCH}", key
        ).fetchone()
    return Chat(**row) if row else None


@router.put("/projects/{project_id}/teams-chat")
def set_chat(project_id: str, data: ConnectChat, user: SignedIn, conn: DbConnection) -> Chat:
    key = project_key(conn, user.user_id, project_id)
    url = data.webhook.get_secret_value().strip()
    if not data.name.strip():
        raise HTTPException(422, "Enter a group chat name.")
    if error := webhook_error(url):
        raise HTTPException(422, error)
    chat = Chat(chat_id=uuid4(), chat_name=data.name.strip(), last_attempt=None, accepted=None)
    with connect(accounts=True) as db:
        # A new destination must never inherit the original group's message IDs.
        db.execute("DELETE FROM pm_auth.project_chats WHERE user_id=%s AND project_id=%s", key[:2])
        db.execute(
            """INSERT INTO pm_auth.project_chats
               (user_id, project_id, project_created_at, chat_id, chat_name, webhook)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (*key, chat.chat_id, chat.chat_name, url),
        )
    return chat


@router.delete("/projects/{project_id}/teams-chat", status_code=204)
def disconnect(project_id: str, user: SignedIn, conn: DbConnection) -> None:
    remove_chat(project_key(conn, user.user_id, project_id))


def remove_chat(key: ProjectKey) -> None:
    with connect(accounts=True) as db:
        db.execute(f"DELETE FROM pm_auth.project_chats WHERE {_MATCH}", key)


def cleanup_chat(key: ProjectKey) -> None:
    try:
        remove_chat(key)
    except (DatabaseUnavailable, psycopg.Error):
        # Project deletion has already committed. A replacement has a different created_at.
        logger.warning("Could not remove the deleted project's Teams configuration.")


DEFAULT_TEMPLATE = """New submission #{number}
Project: {project}
Submission date: {date}
Subject: {subject}
Assigned teams: {teams}
Drawings: {drawings}
Status: {status}"""

TOKENS = ("project", "number", "date", "subject", "teams", "mentions", "everyone", "drawings", "status", "note",
          "extra_charge_id", *DRAWING_FIELDS)
_TOKEN = re.compile(r"\{([a-z_]+)\}")


class MentionPerson(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[\p{L}\p{M}\p{N} ._'’()-]+$")
    upn: str = Field(max_length=254, pattern=r"^[a-zA-Z0-9._'#+-]+@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$")
    team_ids: list[DbId] = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("Enter a display name.")
        return name.strip()

    @field_validator("upn")
    @classmethod
    def normalize_upn(cls, upn: str) -> str:
        return upn.lower()


class TeamsTemplate(BaseModel):
    template: str = Field(max_length=3000)
    people: list[MentionPerson] = Field(default_factory=list, max_length=100)

    @field_validator("people")
    @classmethod
    def unique_people(cls, people: list[MentionPerson]) -> list[MentionPerson]:
        # Teams identifies each entity by the <at>display name</at> in the card.
        if len({p.upn for p in people}) != len(people) or len({p.name.casefold() for p in people}) != len(people):
            raise ValueError("Use a unique name and Microsoft sign-in for each person.")
        return people

    @field_validator("template")
    @classmethod
    def check_fields(cls, value: str) -> str:
        if "{everyone}" in value and (value.count("{mentions}") > 1 or value.count("{everyone}") > 1):
            raise ValueError("Use each audience field only once when tagging the whole chat.")
        remaining = _TOKEN.sub("", value)
        if not value.strip() or "{" in remaining or "}" in remaining or set(_TOKEN.findall(value)) - set(TOKENS):
            raise ValueError("Use a non-empty template with the available fields.")
        return value.strip()


def template_settings(db: Connection, owner: UUID) -> TeamsTemplate:
    row = db.execute("SELECT template, people FROM pm_auth.teams_templates WHERE user_id=%s", (owner,)).fetchone()
    return TeamsTemplate(**row) if row else TeamsTemplate(template=DEFAULT_TEMPLATE)


def account_template(db: Connection, owner: UUID) -> str:
    return template_settings(db, owner).template


@router.get("/teams-template")
def get_template(user: SignedIn) -> dict:
    with connect(accounts=True) as db:
        return {**template_settings(db, user.user_id).model_dump(), "default": DEFAULT_TEMPLATE, "fields": TOKENS}


@router.put("/teams-template")
def save_template(data: TeamsTemplate, user: SignedIn) -> TeamsTemplate:
    with connect(accounts=True) as db:
        if "people" not in data.model_fields_set:
            data.people = template_settings(db, user.user_id).people
        db.execute("""INSERT INTO pm_auth.teams_templates (user_id, template, people) VALUES (%s, %s, %s)
                      ON CONFLICT (user_id) DO UPDATE SET template=excluded.template, people=excluded.people""",
                   (user.user_id, data.template, Jsonb(data.model_dump()["people"])))
    return data


class Recipient(NamedTuple):
    name: str
    user_id: str  # Microsoft sign-in or Entra object ID
    login: str = ""  # Only used for matching the live roster against saved sign-ins.


def adaptive_card(text: str, people: list[Recipient] | None = None, marker: str = "",
                  parts: list[dict] | None = None) -> dict:
    # Teams parses TextBlock as Markdown. A standalone "--" in user text
    # can underline the entire preceding paragraph and turn it into a heading.
    blocks = []
    entities = [{"type": "mention", "text": f"<at>{p.name}</at>",
                 "mentioned": {"id": p.user_id, "name": p.name}} for p in people or []]
    tags = " ".join(item["text"] for item in entities)
    spacing = "None"
    lines = [[]]
    for part in parts or [{"text": text, "field": "", "changed": False}]:
        value = marker if part["field"] == "mentions" else part["text"]
        for i, piece in enumerate(value.replace("\r\n", "\n").replace("\r", "\n").split("\n")):
            if i:
                lines.append([])
            if piece:
                lines[-1].append((piece, part["changed"], part["field"]))
    after_update = False
    for pieces in lines:
        line = "".join(piece for piece, _, _ in pieces)
        if not line.strip():
            spacing = "Default"
            continue
        if after_update and any(field == "date" for _, _, field in pieces):
            spacing = "Medium"
        after_update = any(field == "update" for _, _, field in pieces)
        weight = "Default" if blocks else "Bolder"
        subject_line = any(field == "subject" for _, _, field in pieces) or (
            not parts and line.lstrip().casefold().startswith("subject:")
        )
        size = "Medium" if subject_line else "Default"
        if not marker and not any(red for _, red, _ in pieces):
            pieces = [(line, False, "")]
        if marker and marker in line and not any(field and field != "mentions" for _, _, field in pieces):
            # Only the template field can introduce Teams markup, never a subject or a note.
            content = escape(line, quote=False).replace(marker, tags)
            blocks.append({"type": "TextBlock", "spacing": spacing, "wrap": True, "weight": weight,
                           "text": content})
        else:
            runs = []
            for piece, red, _ in pieces:
                if marker and piece == marker:
                    # Mentions require a TextBlock. Keep adjacent rich text styled.
                    if runs:
                        blocks.append({"type": "RichTextBlock", "spacing": spacing, "inlines": runs})
                        runs = []
                    blocks.append({"type": "TextBlock", "spacing": "None", "wrap": True, "text": tags})
                    spacing = "None"
                    continue
                run = {"type": "TextRun", "text": piece, "size": size, "weight": weight}
                if red:
                    run["color"] = "Attention"
                runs.append(run)
            if runs:
                blocks.append({"type": "RichTextBlock", "spacing": spacing, "inlines": runs})
        spacing = "Small" if len(blocks) == 1 else "None"
    card = {"type": "AdaptiveCard", "version": "1.2", "body": blocks}
    if entities:
        card["msteams"] = {"entities": entities}
    return card


def post_card(url: str, payload: dict) -> dict | None:
    # Only call a validated Microsoft host. Do not follow redirects or log the signed URL.
    if webhook_error(url):
        return None
    parts = urlsplit(url)
    client = HTTPSConnection(parts.hostname, timeout=15)
    try:
        client.request("POST", parts.path + "?" + parts.query, json.dumps(payload, ensure_ascii=False).encode(),
                       {"Content-Type": "application/json"})
        with client.getresponse() as response:
            if not 200 <= response.status < 300:
                return None
            # Stock Workflows usually respond with an empty 202. This only acknowledges receipt.
            if response.status == 202:
                return {}
            try:
                result = json.loads(response.read(16384))
            except (ValueError, RecursionError):
                return {}
            return result if isinstance(result, dict) else {}
    finally:
        client.close()


class MessageAction(BaseModel):
    operation: Literal["update"]
    text: str = Field(min_length=1, max_length=5000)
    version: UUID


class TrackAction(BaseModel):
    operation: Literal["track"]
    version: UUID


def message_ids(result: dict) -> tuple[str | None, str | None]:
    conversation = result.get("conversationId")
    mid = result.get("id")
    if (isinstance(conversation, str) and re.fullmatch(r"19:[a-zA-Z0-9_.:+-]{1,250}@thread\.v2", conversation)
            and isinstance(mid, str) and re.fullmatch(r"[0-9]{1,30}", mid)):
        return conversation, mid
    return None, None


def message_state(db: Connection, key: ProjectKey, chat_id: UUID, submission: dict) -> dict:
    row = db.execute(
        f"""SELECT m.* FROM pm_auth.project_chats c LEFT JOIN pm_auth.teams_messages m
            ON m.chat_id=c.chat_id AND m.submission_id=%s WHERE {_MATCH} AND c.chat_id=%s""",
        (submission["submission_id"], *key, chat_id),
    ).fetchone()
    if not row:
        raise HTTPException(409, "Teams settings changed. Reopen this submission to check the group.")
    return row


def chat_members(url: str) -> list[Recipient]:
    # No attachments or submission data in the lookup. A stock workflow's 202
    # is not a member list and must never trigger an untagged fallback post.
    try:
        result = post_card(url, {"operation": "members"})
    except Exception:
        result = None
    if (not result or result.get("operation") != "members" or result.get("ok") is not True
            or not isinstance(result.get("members"), list)):
        raise HTTPException(422, "Nothing sent. The Teams workflow needs the members step for individual tags in replies or group messages.")
    members = result["members"]
    if not members or result.get("complete") is not True:
        raise HTTPException(422, "Nothing sent. Teams did not return the complete group chat member list.")
    recipients: dict[UUID, Recipient] = {}
    names = set()
    for member in members:
        try:
            uid = UUID(str(member["userId"]))
            name = member["displayName"]
            if not uid.int or not isinstance(name, str) or not name.strip() or re.search(r"[<>&\x00-\x1f]", name):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise HTTPException(422, "Nothing sent. Check the Microsoft user IDs and names for all group members.") from None
        if uid in recipients:
            continue
        label = " ".join(name.split())
        # The card must have a distinct <at> label for each user, even for namesakes.
        unique = label
        suffix = 2
        while unique.casefold() in names:
            unique = f"{label} ({suffix})"
            suffix += 1
        names.add(unique.casefold())
        login = member.get("userPrincipalName") or member.get("email")
        recipients[uid] = Recipient(unique, str(uid), login.strip().lower() if isinstance(login, str) else "")
    return list(recipients.values())


def assigned_people(settings: TeamsTemplate, submission: dict) -> list[Recipient]:
    if "{mentions}" not in settings.template:
        return []
    teams = set(submission["team_ids"] or [])
    return [Recipient(p.name, p.upn) for p in settings.people if not teams.isdisjoint(p.team_ids)]


def mention_names(people: list[Recipient]) -> str:
    return " ".join(f"@{p.name}" for p in people)


def notification_people(settings: TeamsTemplate, submission: dict, url: str) -> list[Recipient]:
    assigned = assigned_people(settings, submission)
    if len(assigned) > 20:
        raise HTTPException(422, "Nothing sent. Select at most 20 individual mentions.")
    if not assigned or "{everyone}" not in settings.template:
        return assigned
    # Chat-wide notifications require Entra IDs for named mentions.
    members = chat_members(url)
    leads = []
    for person in assigned:
        matches = [m for m in members if m.login == person.user_id]
        if len(matches) != 1:
            raise HTTPException(422, "Nothing sent. Check the assigned Microsoft sign-ins against the group's "
                                "members. The workflow must return email or userPrincipalName for matching.")
        leads.append(matches[0])
    return leads


def latest_text(settings: TeamsTemplate, submission: dict) -> str:
    return render(settings.template, submission, mention_names(assigned_people(settings, submission)), "Everyone")


def message_snapshot(settings: TeamsTemplate, submission: dict, previous: dict | None = None) -> dict:
    # Preserve the original layout. Removing a sharing field from Account
    # also revokes it for replies to earlier messages.
    template = previous["template"] if previous else settings.template
    data = dict(submission)
    if "{note}" not in settings.template:
        data["extra_notes"] = []
    for key in ("note", "extra_charge_id"):
        if "{" + key + "}" not in settings.template:
            data[key] = ""
    return teams_updates.snapshot(template, data, mention_names(assigned_people(settings, submission)),
                                  "Everyone" if "{everyone}" in settings.template else "")


def details(key: ProjectKey, chat_id: UUID, submission: dict) -> dict:
    with connect(accounts=True) as db:
        row = message_state(db, key, chat_id, submission)
        settings = template_settings(db, key[0])
        mentions = mention_names(assigned_people(settings, submission))
        audience = mentions
        everyone = "Everyone" if "{everyone}" in settings.template else ""
        if everyone:
            audience = f"{mentions} · Everyone" if mentions else everyone
        current = message_snapshot(settings, submission, row["last_snapshot"])
        parts = teams_updates.updated(row["last_snapshot"], current)
        return {"version": row["version"], "original": row["original_text"],
                "changes": None if parts is None else teams_updates.plain(parts),
                "update_parts": parts or [],
                "update_mentions": " · ".join(p["text"] for p in parts or []
                                             if p["field"] in ("mentions", "everyone")),
                "share_note": "{note}" in settings.template and "{note}" in current["template"],
                "mentions": audience,
                "current": latest_text(settings, submission)}


def everyone_payload(text: str, group_marker: str, people: list[Recipient], marker: str) -> dict:
    # The workflow binds <GROUP_ID> to the same fixed chat as its Graph POST.
    # Escape user text first: only these generated markers can become <at> tags.
    mentions = [{"id": 0, "mentionText": "Everyone", "mentioned": {"conversation": {
        "id": "<GROUP_ID>", "displayName": "Everyone", "conversationIdentityType": "chat",
    }}}]
    html = escape(text).replace(group_marker, '<at id="0">Everyone</at>')
    tags = []
    for index, person in enumerate(people, 1):
        mentions.append({"id": index, "mentionText": person.name, "mentioned": {"user": {
            "id": person.user_id, "displayName": person.name, "userIdentityType": "aadUser",
        }}})
        tags.append(f'<at id="{index}">{escape(person.name)}</at>')
    if marker:
        html = html.replace(marker, " ".join(tags))
    title, *lines = html.splitlines()
    content = "<br>".join([f"<strong>{title}</strong>", *lines])
    return {"operation": "createEveryone", "graphMessage": {
        "body": {"contentType": "html", "content": content}, "mentions": mentions,
    }}


def confirmed_everyone(result: dict, people: list[Recipient]) -> bool:
    # A 202 from a stock webhook is not evidence of a group mention.
    chat, mid = message_ids({"conversationId": result.get("chatId"), "id": result.get("id")})
    mentions = result.get("mentions")
    if not chat or not mid or not isinstance(mentions, list):
        return False
    group = False
    users = set()
    for entry in mentions:
        if not isinstance(entry, dict) or not isinstance(entry.get("mentioned"), dict):
            return False
        identity = entry["mentioned"]
        conversation = identity.get("conversation")
        if (isinstance(conversation, dict) and conversation.get("id") == chat
                and conversation.get("conversationIdentityType") == "chat"):
            group = True
        user = identity.get("user")
        if isinstance(user, dict) and isinstance(user.get("id"), str):
            users.add(user["id"].lower())
    return group and users == {p.user_id for p in people}


def workflow_payload(text: str, people: list[Recipient] | None = None, marker: str = "",
                     parts: list[dict] | None = None) -> dict:
    return {"type": "message", "operation": "create", "attachments": [{
        "contentType": "application/vnd.microsoft.card.adaptive", "content": adaptive_card(text, people, marker, parts),
    }]}


def notify(key: ProjectKey, chat_id: UUID, submission: dict, change: MessageAction | TrackAction | None = None) -> None:
    sid = submission["submission_id"]
    operation = change.operation if change else "create"
    with connect(accounts=True) as db:
        # Serialize clicks from different tabs and keep the destination stable during delivery.
        target = db.execute(
            f"SELECT webhook FROM pm_auth.project_chats WHERE {_MATCH} AND chat_id=%s FOR KEY SHARE",
            (*key, chat_id),
        ).fetchone()
        if not target:
            raise HTTPException(409, "Teams settings changed. Reopen this submission to check the group.")
        lock = db.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s,0)) AS ok",
                          (f"teams:{chat_id}:{sid}",)).fetchone()
        if not lock["ok"]:
            raise HTTPException(409, "A Teams request is in progress. Check Teams before retrying.")
        row = message_state(db, key, chat_id, submission)
        if row["version"] != (change.version if change else None):
            raise HTTPException(409, "This message changed. Reopen the submission to see its latest state.")
        settings = template_settings(db, key[0])
        current = message_snapshot(settings, submission, row["last_snapshot"] if operation == "update" else None)
        if operation == "track":
            if not row["version"] or row["last_snapshot"] is not None:
                raise HTTPException(409, "Tracking is only available for earlier messages without a baseline.")
            db.execute("""UPDATE pm_auth.teams_messages SET last_snapshot=%s, version=%s
                          WHERE chat_id=%s AND submission_id=%s""", (Jsonb(current), uuid4(), chat_id, sid))
            return
        people = []
        parts = None
        marker = group_marker = ""
        if operation == "update":
            parts = teams_updates.updated(row["last_snapshot"], current)
            if not parts:
                raise HTTPException(409, "There are no tracked changes to send.")
            text = card_text = teams_updates.plain(parts)
            if change.text != text:
                raise HTTPException(409, "The submission changed. Check the latest changes before sending.")
            current["update_number"] = row["last_snapshot"].get("update_number", 0) + 1
            # Send a fresh notification with the same audience rules as the original.
            if current["values"].get("mentions"):
                people = notification_people(settings.model_copy(update={"template": current["template"]}),
                                             submission, target["webhook"])
                marker = uuid4().hex
            if current["values"].get("everyone"):
                group_marker = "<GROUP_ID>"
        else:
            people = notification_people(settings, submission, target["webhook"])
            # Keep the placeholder distinct from arbitrary text in notes or drawing names.
            marker = uuid4().hex if people else ""
            group_marker = uuid4().hex if "{everyone}" in settings.template else ""
            text = card_text = render(settings.template, submission, marker, group_marker)
            if marker:
                text = text.replace(marker, mention_names(people))
            if group_marker:
                text = text.replace(group_marker, "Everyone")
        if not text:
            raise HTTPException(422, "The Teams message is empty.")
        if len(text) > 5000:
            raise HTTPException(422, "Teams message exceeds 5000 characters. Shorten the template or use {drawings} for the count.")
        if group_marker and parts:
            html, mentions = teams_updates.everyone_html(parts, people, group_marker)
            payload = {"operation": "createEveryone", "graphMessage": {
                "body": {"contentType": "html", "content": html}, "mentions": mentions}}
        elif group_marker:
            payload = everyone_payload(card_text, group_marker, people, marker)
        else:
            card_parts = parts
            if not change and (marker or current["values"].get("subject")):
                card_parts = teams_updates.message_parts(current)
            payload = workflow_payload(card_text, people, marker, card_parts)
        if len(json.dumps(payload, ensure_ascii=False).encode()) > 26000:
            raise HTTPException(422, "Shorten the Teams message before sending.")
        started = datetime.now(timezone.utc)
        try:
            result = post_card(target["webhook"], payload)
        except Exception:
            result = None
        accepted = result is not None and result.get("ok") is not False and result.get("succeeded") is not False
        if group_marker:
            accepted = accepted and confirmed_everyone(result, people)
        if accepted:
            if not change:
                db.execute("""INSERT INTO pm_auth.teams_messages
                              (chat_id, submission_id, original_text, version, last_snapshot)
                              VALUES (%s,%s,%s,%s,%s)""",
                           (chat_id, sid, text, uuid4(), Jsonb(current)))
            else:
                db.execute("""UPDATE pm_auth.teams_messages SET version=%s,
                              last_snapshot=COALESCE(%s, last_snapshot) WHERE chat_id=%s AND submission_id=%s""",
                           (uuid4(), Jsonb(current) if parts else None, chat_id, sid))
        db.execute("""UPDATE pm_auth.project_chats SET last_attempt=%s, accepted=%s
                      WHERE chat_id=%s AND (last_attempt IS NULL OR last_attempt < %s)""",
                   (started, accepted, chat_id, started))
    if not accepted:
        if group_marker:
            raise HTTPException(502, "Everyone mention unconfirmed. Check the chat and the workflow's "
                                "createEveryone Graph step before retrying.")
        raise HTTPException(502, "Delivery unconfirmed. Check the Teams chat before retrying.")
