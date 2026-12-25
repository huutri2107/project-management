import json
from datetime import date
from uuid import uuid4

import pytest

from app.core import accounts, teams_chat
from app.core.config import get_settings
from app.core.db import connect
from app.main import app

URL = ("https://example.environment.api.powerplatform.com:443/powerautomate/automations/"
       "direct/cu/20/workflows/0123456789abcdef0123456789abcdef/triggers/manual/paths/invoke"
       "?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=example-secret")
SPLIT_URL = URL.replace("example.", "default" + "a" * 30 + ".ca.")
CHAT = "/api/projects/A/teams-chat"
CREATE = "/api/projects/A/submissions"


@pytest.fixture
def payload(database, as_owner, monkeypatch):
    monkeypatch.setenv("ACCOUNTS_DATABASE_URL", database)
    get_settings.cache_clear()
    accounts.initialize_accounts()
    owner = app.dependency_overrides[accounts.current_user]()
    with connect() as db:
        db.execute("INSERT INTO pm_auth.users (user_id,username,password_hash,is_admin)"
                   " VALUES (%s, 'owner', 'test', true)", (owner.user_id,))
        db.execute("INSERT INTO projects (project_id) VALUES ('A'),('B')")
        ids = [r["drawing_id"] for r in db.execute(
            "INSERT INTO drawings (project_id,drawing_code) VALUES ('A','01'),('A','02') RETURNING drawing_id"
        )]
        teams = [r["team_id"] for r in db.execute(
            "SELECT team_id FROM teams WHERE team_name IN ('Team 1','Team 2') ORDER BY team_id"
        )]
    return dict(submission_date="2030-01-01", subject="Revision", note="private note", status="V",
                format="S", channel="M", drawing_ids=ids, team_ids=teams, drawing_teams=dict(zip(ids, teams)))


def test_group_per_project(client, payload, monkeypatch):
    calls = []

    def record(url, message):
        with connect() as db:
            committed = db.execute("SELECT count(*) AS n FROM submissions").fetchone()["n"]
        calls.append((url, message, committed))
        return {}

    monkeypatch.setattr(teams_chat, "post_card", record)
    assert client.get(CHAT).json() is None
    settings = dict(name="All teams", webhook=SPLIT_URL)
    saved = client.put(CHAT, json=settings)
    assert saved.status_code == 200 and "example-secret" not in saved.text
    assert client.get(CHAT).json() == saved.json()
    assert client.get("/api/projects/B/teams-chat").json() is None
    other = client.put("/api/projects/B/teams-chat", json=dict(name="Other", webhook=URL)).json()
    assert client.post(CREATE, json=dict(payload, teams_chat_id=saved.json()["chat_id"])).status_code == 422
    assert client.post(CREATE, json=dict(payload, drawing_ids=[])).status_code == 422
    created = client.post(CREATE, json=payload)
    assert created.status_code == 201
    path = f"/api/submissions/{created.json()['submission_id']}/teams-notify/"
    send = path + saved.json()["chat_id"]
    assert client.post(path + other["chat_id"]).status_code == 409
    assert not calls
    assert client.post(send).status_code == 204
    assert len(calls) == 1
    url, message, committed = calls[0]
    assert url == SPLIT_URL and committed == 1
    assert len(message["attachments"]) == 1
    assert "Team 1" in str(message) and "Team 2" in str(message) and "private note" not in str(message)
    assert client.get(CHAT).json()["accepted"] is True
    assert client.post(CREATE, json=payload).status_code == 201
    assert client.put(CHAT, json=settings).json()["chat_id"] != saved.json()["chat_id"]
    assert client.post(send).status_code == 409
    assert client.delete(CHAT).status_code == 204
    assert client.post(send).status_code == 409
    assert len(calls) == 1


def test_chat_timeout_does_not_undo_save(client, payload, monkeypatch):
    def timeout(*args):
        raise TimeoutError()

    monkeypatch.setattr(teams_chat, "post_card", timeout)
    chat = client.put(CHAT, json=dict(name="Group", webhook=URL)).json()
    result = client.post(CREATE, json=payload)
    assert result.status_code == 201
    path = f"/api/submissions/{result.json()['submission_id']}"
    assert client.post(path + "/teams-notify/" + chat["chat_id"]).status_code == 502
    assert client.get(path).status_code == 200
    assert client.get(CHAT).json()["accepted"] is False
    assert client.delete("/api/projects/A").status_code == 204
    with connect(accounts=True) as db:
        assert not db.execute("SELECT 1 FROM pm_auth.project_chats").fetchone()


def test_webhook_errors_do_not_echo_secrets(client, payload):
    for url, reason in (
        (SPLIT_URL.replace("&sig=", "&other="), "Missing webhook signature"),
        (SPLIT_URL.replace("workflows", "other"), "Unrecognized workflow path"),
        (SPLIT_URL.replace(".com", ".com.fake"), "HTTPS link"),
    ):
        response = client.put(CHAT, json=dict(name="Group", webhook=url))
        assert response.status_code == 422 and reason in response.text
        assert "example-secret" not in response.text
    assert client.get(CHAT).json() is None


def test_accept_only_signed_workflow_urls():
    for url in (URL, URL.replace("cu/20/", ""), SPLIT_URL, SPLIT_URL.replace(":443", "")):
        assert teams_chat.webhook_error(url) is None
    for url in (URL.replace("https:", "http:"), URL.replace("example.", "user@example."),
                URL.replace(":443", ":444"), URL.replace(".com", ".com.fake"), URL.split("?")[0],
                SPLIT_URL.replace(".ca.", ".ca.fake."), SPLIT_URL.replace(".ca.", ".."),
                SPLIT_URL.replace(":443", ":443@example.com"), SPLIT_URL.replace("&", r"\&"),
                "https://teams.microsoft.com/l/chat/example", URL.replace("workflows", "other")):
        assert teams_chat.webhook_error(url) is not None


def setup_message(client, payload):
    chat = client.put(CHAT, json=dict(name="Group", webhook=URL)).json()
    sid = client.post(CREATE, json=payload).json()["submission_id"]
    return f"/api/submissions/{sid}/teams-notify/" + chat["chat_id"]


def test_shared_template_scoped_to_account(client, payload, monkeypatch):
    template = "/api/teams-template"
    default = client.get(template).json()["template"]
    assert "{note}" not in default
    for bad in ("", "  ", "{unknown}", "{project.__class__}", "{project"):
        assert client.put(template, json={"template": bad}).status_code == 422
    text = "{project} · #{number}\n{teams} · {drawings} drawings\n{subject}"
    assert client.put(template, json={"template": text}).status_code == 200
    with connect(accounts=True) as db:
        assert teams_chat.account_template(db, uuid4()) == default
    output = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: output.append(body) or {})
    path = setup_message(client, payload)
    assert client.post(path).status_code == 204
    assert output[0]["attachments"][0]["content"]["body"][0]["inlines"][0]["text"] == "A · #001"
    assert output[0]["attachments"][0]["content"]["body"][2]["inlines"][0]["size"] == "Medium"
    assert "private note" not in str(output[0])
    assert client.put(template, json={"template": "{project} {note}"}).status_code == 200
    snapshot = client.get(path).json()
    assert snapshot["original"].startswith("A · #001") and snapshot["current"] == "A private note"
    assert len(output) == 1


def test_auto_mentions_by_assigned_team(client, payload, monkeypatch):
    first, second = payload["team_ids"]
    people = [
        dict(name="An", upn="An@example.com", team_ids=[first, second]),
        dict(name="Bình", upn="binh@example.com", team_ids=[second]),
        dict(name="Other", upn="other@example.com", team_ids=[999999]),
    ]
    template = "/api/teams-template"
    assert "mentions" in client.get(template).json()["fields"]
    settings = dict(template="Submission #{number}\nTag: {mentions}\n{subject}", people=people)
    for invalid in (dict(name="<at>"), dict(upn="invalid"), dict(team_ids=[])):
        assert client.put(template, json=dict(settings, people=[dict(people[0], **invalid)])).status_code == 422
    assert client.put(template, json=dict(settings, people=people * 2)).status_code == 422
    assert client.put(template, json=settings).status_code == 200
    assert client.get(template).json()["people"][0]["upn"] == "an@example.com"
    with connect(accounts=True) as db:
        assert teams_chat.template_settings(db, uuid4()).people == []
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or {})
    path = setup_message(client, dict(payload, subject="Revision {mentions}"))
    info = client.get(path).json()
    assert info["mentions"] == "@An @Bình"
    assert info["current"] == "Submission #001\nTag: @An @Bình\nRevision {mentions}"
    assert not calls
    assert client.post(path).status_code == 204
    card = calls[0]["attachments"][0]["content"]
    assert card["body"][1]["type"] == "TextBlock"
    assert card["body"][1]["text"] == "Tag: <at>An</at> <at>Bình</at>"
    assert card["body"][2]["inlines"][0]["text"] == "Revision {mentions}"
    assert card["msteams"]["entities"] == [
        {"type": "mention", "text": "<at>An</at>", "mentioned": {"id": "an@example.com", "name": "An"}},
        {"type": "mention", "text": "<at>Bình</at>", "mentioned": {"id": "binh@example.com", "name": "Bình"}},
    ]
    assert "other@example.com" not in str(card)
    assert client.get(path).json()["original"] == info["current"]
    assert client.post(path).status_code == 409
    assert len(calls) == 1


def test_mentions_omitted_without_matching_team_or_field(client, payload, monkeypatch):
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or {})
    template = "/api/teams-template"
    person = dict(name="An", upn="an@example.com", team_ids=payload["team_ids"])
    settings = dict(template="{project} | Tags: {mentions}\nMention: {mentions}\n{status}", people=[person])
    assert client.put(template, json=settings).status_code == 200
    path = setup_message(client, dict(payload, team_ids=[], drawing_teams={}))
    assert client.get(path).json()["current"] == "A\nV"
    assert client.post(path).status_code == 204
    assert client.put(template, json={"template": "{project}\n{status}"}).status_code == 200
    assert client.get(template).json()["people"] == [person]
    path = setup_message(client, payload)
    assert client.get(path).json()["mentions"] == ""
    assert client.post(path).status_code == 204
    for call in calls:
        assert call["attachments"][0]["content"] == teams_chat.adaptive_card("A\nV")


def graph_receipt(payload):
    assert payload["operation"] == "createEveryone"
    assert "attachments" not in payload
    chat = "19:example@thread.v2"
    message = json.loads(json.dumps(payload["graphMessage"]).replace("<GROUP_ID>", chat))
    return dict(id="12345", chatId=chat, mentions=message["mentions"])


def test_everyone_is_one_native_chat_tag_without_roster(client, payload, monkeypatch):
    template = "/api/teams-template"
    assert "everyone" in client.get(template).json()["fields"]
    for bad in ("{everyone} {mentions} {mentions}", "{everyone}\n{everyone}"):
        assert client.put(template, json={"template": bad}).status_code == 422
    assert client.put(template, json={"template": "#{number}\n{everyone}\n{subject}"}).status_code == 200
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or graph_receipt(body))
    path = setup_message(client, dict(payload, subject="A & B <at>Someone</at> <GROUP_ID>"))
    assert client.get(path).json()["mentions"] == "Everyone"
    assert not calls
    assert client.post(path).status_code == 204
    assert len(calls) == 1
    message = calls[0]["graphMessage"]
    assert message["body"] == {"contentType": "html", "content": (
        '<strong>#001</strong><br><at id="0">Everyone</at><br>A &amp; B &lt;at&gt;Someone&lt;/at&gt; &lt;GROUP_ID&gt;')}
    assert message["mentions"] == [{"id": 0, "mentionText": "Everyone", "mentioned": {"conversation": {
        "id": "<GROUP_ID>", "displayName": "Everyone", "conversationIdentityType": "chat"}}}]
    state = client.get(path).json()
    assert state["original"].splitlines()[1] == "Everyone"
    assert "link" not in state
    assert client.post(path).status_code == 409
    assert len(calls) == 1


def test_everyone_requires_confirmation_of_chat_mention(client, payload, monkeypatch):
    assert client.put("/api/teams-template", json={"template": "{everyone}"}).status_code == 200
    path = setup_message(client, payload)
    for response in ({}, None, dict(id="12", chatId="19:abc@thread.v2", mentions=[]),
                     dict(id="12", chatId="19:abc@thread.v2", mentions=[{"mentioned": {"conversation": {
                         "id": "19:other@thread.v2", "conversationIdentityType": "chat"}}}])):
        monkeypatch.setattr(teams_chat, "post_card", lambda url, body: response)
        assert client.post(path).status_code == 502
        assert client.get(path).json()["version"] is None


@pytest.mark.parametrize("size", [3, 10, 20])
def test_everyone_and_named_mentions_share_one_message(client, payload, monkeypatch, size):
    people = [dict(name=f"Lead {i}", upn=f"lead{i}@example.org", team_ids=payload["team_ids"]) for i in range(3)]
    settings = dict(template="Team: {mentions}\n{everyone}\n{subject}", people=people)
    template = "/api/teams-template"
    assert client.put(template, json=settings).status_code == 200
    members = [dict(userId=str(uuid4()), displayName=f"Person {i}", email=f"LEAD{i}@example.org") for i in range(size)]
    members[0]["userPrincipalName"] = members[0].pop("email")
    calls = []

    def workflow(url, body):
        calls.append(body)
        if body["operation"] == "members":
            return dict(operation="members", ok=True, complete=True, members=members + members[:1])
        return graph_receipt(body)

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    path = setup_message(client, payload)
    assert client.get(path).json()["mentions"] == "@Lead 0 @Lead 1 @Lead 2 · Everyone"
    assert not calls
    assert client.post(path).status_code == 204
    assert [c["operation"] for c in calls] == ["members", "createEveryone"]
    message = calls[-1]["graphMessage"]
    assert [entry["id"] for entry in message["mentions"]] == [0, 1, 2, 3]
    assert [entry["mentioned"]["user"]["id"] for entry in message["mentions"][1:]] == [
        member["userId"] for member in members[:3]]
    assert message["body"]["content"].count('<at id="0">Everyone</at>') == 1
    assert '<at id="1">Person 0</at>' in message["body"]["content"]
    assert "Person 3" not in str(message) and "example.org" not in str(message)
    names = "@Person 0 @Person 1 @Person 2"
    assert client.get(path).json()["original"].splitlines()[:2] == [f"Team: {names}", "Everyone"]
    assert client.post(path).status_code == 409
    assert len(calls) == 2

    # With no matching team, the whole-chat tag does not require the members step.
    path = setup_message(client, dict(payload, team_ids=[], drawing_teams={}))
    assert client.post(path).status_code == 204
    assert len(calls) == 3
    assert client.get(path).json()["original"].startswith("Everyone\n")

    assert client.put(template, json=dict(settings, template="{everyone} | {mentions}")).status_code == 200
    path = setup_message(client, payload)
    assert client.post(path).status_code == 204
    assert client.get(path).json()["original"] == f"Everyone | {names}"
    assert '<at id="0">Everyone</at> | <at id="1">Person 0</at>' in calls[-1]["graphMessage"]["body"]["content"]

    # Never guess by display name or send a partial notification.
    path = setup_message(client, payload)
    for login in (None, "lead1@example.org"):
        members[0]["userPrincipalName"] = login
        calls.clear()
        response = client.post(path)
        assert response.status_code == 422 and "sign-ins" in response.text
        assert calls == [{"operation": "members"}]


def test_named_mentions_with_everyone_stop_if_roster_is_unusable(client, payload, monkeypatch):
    person = dict(name="An", upn="an@example.org", team_ids=payload["team_ids"])
    settings = dict(template="{everyone}\n{mentions}", people=[person])
    assert client.put("/api/teams-template", json=settings).status_code == 200
    path = setup_message(client, payload)
    calls = []
    response = dict(operation="members", ok=True, complete=True, members=[])
    for result in (None, {}, response, dict(response, members=[{}]), dict(response, complete=False),
                   dict(response, ok=False), dict(response, members=[dict(userId="invalid", displayName="A")])):
        monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or result)
        assert client.post(path).status_code == 422
        assert calls == [{"operation": "members"}]
        assert client.get(path).json()["version"] is None
        calls.clear()


def test_template_drawing_fields_use_submission_indexes(client, payload, monkeypatch):
    template = "/api/teams-template"
    fields = {"drawing_codes", "drawing_list", "indexes", "drawing_list_with_index", "extra_charge_id"}
    settings = client.get(template).json()
    assert fields.issubset(settings["fields"])
    assert "{extra_charge_id}" not in settings["default"]
    with connect() as db:
        db.execute("UPDATE drawings SET drawing_name='Mặt bằng' WHERE drawing_code='01'")
        db.execute("INSERT INTO drawings (project_id, drawing_code) VALUES ('A', 'NOT_SENT')")
    path = setup_message(client, payload)
    updated = dict(payload, submission_date="2030-01-02", additional_cost=True,
                   extra_charge_id="NT-017", revised_ids=payload["drawing_ids"][:1])
    sid = client.post(CREATE, json=updated).json()["submission_id"]
    newer = f"/api/submissions/{sid}/teams-notify/" + path.split("/")[-1]
    assert "NT-017" not in client.get(newer).json()["current"]
    codes = "Submission #{number}\n{drawing_codes}\nStatus: {status}"
    assert client.put(template, json={"template": codes}).status_code == 200
    assert client.get(newer).json()["current"] == "Submission #002\n01\n02\nStatus: V"
    assert client.put(template, json={"template": "{extra_charge_id}\n{drawing_list}\n{indexes}"}).status_code == 200
    assert client.get(path).json()["current"] == "01 · Mặt bằng\n02\n01 · Index 0\n02 · Index 0"
    combined = "{drawings} drawings · {extra_charge_id}\n{drawing_list_with_index}"
    assert client.put(template, json={"template": combined}).status_code == 200
    output = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: output.append(body) or {})
    assert client.post(newer).status_code == 204
    blocks = output[0]["attachments"][0]["content"]["body"]
    assert [block["inlines"][0]["text"] for block in blocks] == [
        "2 drawings · NT-017", "01 · Mặt bằng · Index a", "02 · Index 0",
    ]
    assert "NOT_SENT" not in str(output[0])
    assert client.get(path).json()["current"] == "2 drawings\n01 · Mặt bằng · Index 0\n02 · Index 0"


def test_empty_fields_omit_labels_without_losing_data(client, payload, monkeypatch):
    path = setup_message(client, dict(payload, team_ids=[], drawing_teams={}, subject="", note="   "))
    template = ("Submission #{number}\nSubject: {subject}\nAssigned teams: {teams}\n{indexes}\n"
                "Status: {status} · ID Extra charges: {extra_charge_id}\n{extra_charge_id}\n"
                "Note: {note}\nFolder: C:\\Drawings")
    assert client.put("/api/teams-template", json={"template": template}).status_code == 200
    expected = "Submission #001\n01 · Index 0\n02 · Index 0\nStatus: V\nFolder: C:\\Drawings"
    assert client.get(path).json()["current"] == expected
    cards = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: cards.append(body) or {})
    assert client.post(path).status_code == 204
    assert cards[0]["attachments"][0]["content"] == teams_chat.adaptive_card(expected)


def test_empty_field_sections_keep_zero_and_multiline_values(payload):
    submission = dict(payload, submission_date=date(2030, 1, 1),
                      project_id="A", versand_nr=1, team_name=None, drawings=[], drawing_count=0,
                      extra_charge_id="--", note="Review · A, B\nCheck {teams}")
    template = ("Teams: {teams} | {project} · NT: {extra_charge_id} · {drawings} drawings\n"
                "List: {indexes}\nNote: {note}")
    assert teams_chat.render(template, submission) == "A · 0 drawings\nNote: Review · A, B\nCheck {teams}"


def test_teams_card_keeps_drawing_lines_and_empty_charge_id_in_normal_size():
    lines = ["New submission #037", "Subject: Revision", "Assigned teams: Team 1",
             "32R-08291-BW07 · Bewehrungsplan · Index a", "--", "# Note", "==="]
    text = "\r\n".join(lines)
    card = teams_chat.workflow_payload(text)["attachments"][0]["content"]
    assert all(block["type"] == "RichTextBlock" for block in card["body"])
    runs = [block["inlines"][0] for block in card["body"]]
    assert [run["text"] for run in runs] == lines
    assert all(run["type"] == "TextRun" for run in runs)
    assert runs[1]["size"] == "Medium"
    assert all(run["size"] == "Default" for i, run in enumerate(runs) if i != 1)
    assert runs[0]["weight"] == "Bolder"
    assert all(run["weight"] == "Default" for run in runs[1:])


def test_reject_retired_actions_after_renumber(client, payload, monkeypatch):
    path = setup_message(client, payload)
    calls = []
    conv = "19:example@thread.v2"

    def workflow(url, body):
        calls.append(body)
        if body["operation"] == "create":
            return {"conversationId": conv, "id": "12345"}
        assert "attachments" not in body
        assert body["messageId"] == "12345" and body["conversationId"] == conv
        return dict(ok=True, operation=body["operation"], messageId="12345", conversationId=conv, id="8888")

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    assert client.post(path).status_code == 204
    assert client.post(path).status_code == 409
    old = client.get(path).json()
    assert "link" not in old
    assert client.post(CREATE, json=dict(payload, submission_date="2029-12-01")).status_code == 201
    assert "#002" in client.get(path).json()["current"] and "#001" in old["original"]
    edit = dict(operation="edit", version=old["version"], text="Updated #002")
    assert client.post(path, json=edit).status_code == 422
    assert len(calls) == 1
    for operation in ("link", "reply"):
        change = dict(operation=operation, version=old["version"], text="Unused")
        assert client.post(path, json=change).status_code == 422
    assert len(calls) == 1


def test_update_posts_new_card_with_full_original_layout_and_red_changes(client, payload, monkeypatch):
    conv = "19:original@thread.v2"
    calls = []
    template = "{project} #{number}\n{date}\n{indexes}\n{subject}\n{note}\n{teams}\n{status}"
    assert client.put("/api/teams-template", json={"template": template}).status_code == 200

    def workflow(url, body):
        calls.append(body)
        if body["operation"] == "create":
            return {"conversationId": conv, "id": "444"}
        raise AssertionError("Expected a new Teams card")

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    path = setup_message(client, payload)
    sub = path.split("/teams-notify")[0]
    assert client.post(path).status_code == 204
    initial = client.get(path).json()
    assert initial["changes"] == ""
    action = dict(operation="update", version=initial["version"], text="invented change")
    assert client.post(path, json=action).status_code == 409
    with connect() as db:
        third = db.execute("INSERT INTO drawings (project_id,drawing_code) VALUES ('A','03') RETURNING drawing_id").fetchone()
    first = payload["drawing_ids"][0]
    edit = dict(submission_date="2030-01-05", subject="Revised", status="P", note="Check <level> & section",
                drawing_ids=[first, third["drawing_id"]], team_ids=payload["team_ids"][:1])
    assert client.patch(sub, json=edit).status_code == 200
    assert len(calls) == 1
    with connect() as db:
        db.execute("UPDATE submission_items SET revision_index='a' WHERE drawing_id=%s", (first,))
    delta = client.get(path).json()["changes"]
    assert delta == ("A #001\n05 Jan 2030\n01 · Index a\n03 · Index 0\nRevised\n#Update 01 !!!\n"
                     "Check <level> & section\nTeam 1\nP\nRemoved drawing: 02")
    assert "private note" not in delta
    assert client.post(path, json=action).status_code == 409  # stale or edited delta
    assert len(calls) == 1
    action["text"] = delta
    assert client.post(path, json=action).status_code == 204
    assert len(calls) == 2
    update = calls[-1]
    assert update["operation"] == "create" and "graphReply" not in update
    runs = [r for b in update["attachments"][0]["content"]["body"] for r in b["inlines"]]
    red = [r["text"].strip() for r in runs if r.get("color") == "Attention"]
    assert "Index a" in red and "01" not in red and "Revised" in red
    assert "#Update 01 !!!" in red and "Check <level> & section" in red
    after = client.get(path).json()
    assert after["original"] == initial["original"]
    assert after["changes"] == "" and after["version"] != initial["version"]
    assert client.post(path, json=action).status_code == 409
    assert client.patch(sub, json={"note": ""}).status_code == 200
    latest = client.get(path).json()
    assert latest["changes"] == "A #001\n05 Jan 2030\n01 · Index a\n03 · Index 0\nRevised\n#Update 02 !!!\nTeam 1\nP\nNote removed"
    assert [p["text"].strip() for p in latest["update_parts"] if p["changed"]] == ["#Update 02 !!!", "Note removed"]
    assert client.post(path, json=dict(operation="reply", version=latest["version"], text="Manual")).status_code == 422
    assert client.get(path).json()["changes"] == latest["changes"]


def test_update_keeps_original_template_and_highlights_only_new_values(client, payload, monkeypatch):
    calls = []
    template = "New submission #{number}\nDeadline: {date}\n{indexes}\nNote: {note}\n{status}"
    assert client.put("/api/teams-template", json={"template": template}).status_code == 200
    path = setup_message(client, dict(payload, note=""))
    sub = path.split("/teams-notify")[0]
    chat = "19:test@thread.v2"

    def workflow(url, body):
        calls.append(body)
        if body["operation"] == "create":
            return dict(id="123", conversationId=chat)
        raise AssertionError("Expected a new Teams card")

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    assert client.post(path).status_code == 204
    assert client.put("/api/teams-template", json={"template": "Different {note}"}).status_code == 200
    assert client.get(path).json()["changes"] == ""
    assert client.patch(sub, json={"note": "New <b>note</b> & {teams}"}).status_code == 200
    data = client.get(path).json()
    assert data["changes"] == ("New submission #001\nDeadline: 01 Jan 2030\n01 · Index 0\n02 · Index 0\n"
                               "Note: New <b>note</b> & {teams}\nV\nSubject: #Update 01 !!!")
    assert client.post(path, json=dict(operation="update", version=data["version"], text=data["changes"])).status_code == 204
    runs = [r for b in calls[-1]["attachments"][0]["content"]["body"] for r in b["inlines"]]
    assert [r["text"] for r in runs if r.get("color")] == ["New <b>note</b> & {teams}", "Subject: #Update 01 !!!"]
    assert client.patch(sub + "/date", json={"submission_date": "2030-01-03"}).status_code == 200
    data = client.get(path).json()
    assert [p["text"] for p in data["update_parts"] if p["changed"]] == ["03 Jan 2030", "\nSubject: #Update 02 !!!"]
    assert client.put("/api/teams-template", json={"template": "{date}"}).status_code == 200
    assert "New <b>note" not in client.get(path).json()["changes"]


def test_private_drawing_changes_do_not_leak_into_date_only_reply(client, payload, monkeypatch):
    assert client.put("/api/teams-template", json={"template": "Deadline: {date}"}).status_code == 200
    path = setup_message(client, payload)
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: {})
    assert client.post(path).status_code == 204
    with connect() as db:
        db.execute("UPDATE submission_items SET revision_index='b'")
    assert client.get(path).json()["changes"] == ""
    sub = path.split("/teams-notify")[0]
    assert client.patch(sub + "/date", json={"submission_date": "2030-01-02"}).status_code == 200
    assert client.get(path).json()["changes"] == "Deadline: 02 Jan 2030\nSubject: #Update 01 !!!"


def test_mention_stays_below_teams_across_updates(client, payload, monkeypatch):
    first, second = payload["team_ids"]
    person = dict(name="Phi Tinh", upn="phi@example.org", team_ids=[first])
    template = "{subject}\nAssigned teams: {teams} {mentions}\n{indexes}\n{note}"
    assert client.put("/api/teams-template", json=dict(template=template, people=[person])).status_code == 200
    cards = []

    def workflow(url, body):
        cards.append(body["attachments"][0]["content"])
        return {}

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    path = setup_message(client, dict(payload, team_ids=[first], drawing_teams={}, note=""))
    sub = path.split("/teams-notify")[0]
    assert client.post(path).status_code == 204
    for patch in [dict(team_ids=[first, second], drawing_teams=payload["drawing_teams"], note=""),
                  dict(note="New info")]:
        assert client.patch(sub, json=patch).status_code == 200
        data = client.get(path).json()
        assert "Assigned teams: Team 1 · Team 2\n@Phi Tinh\n" in data["changes"]
        assert client.post(path, json=dict(operation="update", version=data["version"], text=data["changes"])).status_code == 204
    for i, card in enumerate(cards):
        assert all(run["size"] == "Medium" for run in card["body"][0]["inlines"])
        if i:
            assert card["body"][1]["inlines"][0]["text"] == f"#Update {i:02d} !!!"
        line, mention = card["body"][2:4] if i else card["body"][1:3]
        runs = line["inlines"]
        assert all(r["size"] == "Default" for r in runs)
        assert "".join(r["text"] for r in runs) == "Assigned teams: " + ("Team 1" if not i else "Team 1 · Team 2")
        assert (runs[-1].get("color") == "Attention") == (i == 1)
        assert mention["type"] == "TextBlock" and mention["text"] == "<at>Phi Tinh</at>"
        assert card["msteams"]["entities"][0]["mentioned"]["id"] == person["upn"]


def test_failed_update_keeps_snapshot_and_only_mentions_assigned_people(client, payload, monkeypatch):
    person = dict(name="An", upn="an@example.org", team_ids=payload["team_ids"])
    template = "#{number}\nAssigned teams: {teams}\n{indexes}\n{mentions}"
    assert client.put("/api/teams-template", json=dict(template=template, people=[person])).status_code == 200
    calls = []

    def workflow(url, body):
        calls.append(body)
        return None if len(calls) == 2 else {}

    monkeypatch.setattr(teams_chat, "post_card", workflow)
    path = setup_message(client, payload)
    sub = path.split("/teams-notify")[0]
    assert client.post(path).status_code == 204
    assert client.patch(sub, json={"note": "secret"}).status_code == 200
    assert client.get(path).json()["changes"] == ""
    assert client.patch(sub, json=dict(note="secret", team_ids=payload["team_ids"],
                        drawing_teams=dict(zip(payload["drawing_ids"], reversed(payload["team_ids"]))))).status_code == 200
    assert client.get(path).json()["changes"] == ""
    team = payload["team_ids"][0]
    assert client.patch(sub, json={"note": "secret", "team_ids": [team],
                                   "drawing_teams": dict.fromkeys(payload["drawing_ids"], team)}).status_code == 200
    previous = client.get(path).json()
    assert "Assigned teams: Team 1\n01 · Index 0\n02 · Index 0" in previous["changes"]
    assert "· Team:" not in previous["changes"]
    assert [p["text"] for p in previous["update_parts"] if p["changed"]] == ["Team 1", "\nSubject: #Update 01 !!!"]
    assert client.post(path, json=dict(operation="update", version=previous["version"], text=previous["changes"])).status_code == 502
    assert client.get(path).json() == previous
    assert "link" not in previous
    assert client.post(path, json=dict(operation="update", version=previous["version"], text=previous["changes"])).status_code == 204
    assert [c["operation"] for c in calls] == ["create"] * 3
    card = calls[-1]["attachments"][0]["content"]
    assert "secret" not in str(card) and "private note" not in str(card)
    assert card["msteams"]["entities"][0]["mentioned"]["id"] == "an@example.org"
    assert client.get(path).json()["changes"] == ""


def test_numbered_updates_are_per_submission_and_compare_to_last_accepted_card(client, payload, monkeypatch):
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or {})
    template = "Submission #{number}\nSubject: {subject}\nSubmission date: {date}\n{note}"
    assert client.put("/api/teams-template", json={"template": template}).status_code == 200
    path = setup_message(client, dict(payload, subject="Revision Block A", note=""))
    sub = path.split("/teams-notify")[0]
    assert client.post(path).status_code == 204
    assert client.patch(sub, json={"note": "Draft"}).status_code == 200
    assert client.patch(sub, json={"note": "Final"}).status_code == 200
    for n, changes in enumerate([["Final"], ["03 Jan 2030"], ["New note"]], 1):
        if n == 2:
            assert client.patch(sub + "/date", json={"submission_date": "2030-01-03"}).status_code == 200
        if n == 3:
            assert client.patch(sub, json={"note": "New note"}).status_code == 200
        data = client.get(path).json()
        label = f"#Update {n:02d} !!!"
        assert f"Submission #001\nSubject: Revision Block A\n{label}\n\nSubmission date: " in data["changes"]
        assert len(calls) == n
        action = dict(operation="update", text=data["changes"], version=data["version"])
        assert client.post(path, json=action).status_code == 204
        assert calls[-1]["operation"] == "create"
        assert calls[0]["attachments"][0]["content"]["body"][2]["spacing"] == "None"
        assert calls[-1]["attachments"][0]["content"]["body"][3]["spacing"] == "Medium"
        runs = [r for b in calls[-1]["attachments"][0]["content"]["body"] for r in b["inlines"]]
        assert [r["text"].strip() for r in runs if r.get("color") == "Attention"] == [label, *changes]
        assert client.get(sub).json()["subject"] == "Revision Block A"
        assert client.get(path).json()["changes"] == ""
        assert client.post(path, json=action).status_code == 409
    second = client.post(CREATE, json=dict(payload, submission_date="2030-01-05")).json()["submission_id"]
    second_sub = f"/api/submissions/{second}"
    second_path = second_sub + "/teams-notify/" + path.split("/")[-1]
    assert client.post(second_path).status_code == 204
    assert client.patch(second_sub, json={"note": "Another submission"}).status_code == 200
    assert "#Update 01 !!!" in client.get(second_path).json()["changes"]
    assert client.patch(sub, json={"note": "Another edit"}).status_code == 200
    assert "#Update 04 !!!" in client.get(path).json()["changes"]


def test_update_notes_independently(client, payload, monkeypatch):
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or {})
    assert client.put("/api/teams-template", json={"template": "{subject}\n{note}"}).status_code == 200
    path = setup_message(client, dict(payload, note="Keep\nthis", extra_notes=["First"]))
    sub = path.split("/teams-notify")[0]
    assert client.post(path).status_code == 204
    assert client.get(path).json()["original"] == "Revision\nKeep\nthis\nNote 1: First"
    for notes, red in [
        (["First", "Second"], "Note 2: Second"),
        (["Edited", "Second"], "Note 1: Edited"),
        ([None, "Second"], "Previous Note 1 removed"),
        ([None, "Second", "Third"], "Note 2: Third"),
        ([None, "Second", None], "Previous Note 2 removed"),
    ]:
        assert client.patch(sub, json={"note": "Keep\nthis", "extra_notes": notes}).status_code == 200
        assert client.get(sub).json()["extra_notes"] == notes
        data = client.get(path).json()
        assert ("Note 2: Second" if notes[0] else "Note 1: Second") in data["changes"]
        assert [p["text"].strip() for p in data["update_parts"] if p["changed"]][1:] == [red]
        assert client.post(path, json=dict(operation="update", text=data["changes"], version=data["version"])).status_code == 204
        runs = [r for b in calls[-1]["attachments"][0]["content"]["body"] for r in b["inlines"]]
        assert [r["text"] for r in runs if r.get("color") == "Attention"][1:] == [red]
    assert client.patch(sub, json={"note": "Main only"}).status_code == 200
    assert client.get(sub).json()["extra_notes"] == notes
    assert client.put("/api/teams-template", json={"template": "{subject}"}).status_code == 200
    changes = client.get(path).json()["changes"]
    assert "Second" not in changes and "Third" not in changes and "Main only" not in changes


def test_track_legacy_message_without_sending(client, payload, monkeypatch):
    path = setup_message(client, payload)
    sub = path.split("/teams-notify")[0]
    calls = []
    monkeypatch.setattr(teams_chat, "post_card", lambda url, body: calls.append(body) or {})
    assert client.post(path).status_code == 204
    with connect(accounts=True) as db:
        db.execute("UPDATE pm_auth.teams_messages SET last_snapshot=NULL")
    old = client.get(path).json()
    assert old["changes"] is None
    assert client.post(path, json=dict(operation="track", version=old["version"])).status_code == 204
    tracked = client.get(path).json()
    assert tracked["changes"] == ""
    assert client.post(path, json=dict(operation="track", version=tracked["version"])).status_code == 409
    assert client.patch(sub + "/date", json={"submission_date": "2030-01-02"}).status_code == 200
    delta = client.get(path).json()["changes"]
    assert "02 Jan 2030" in delta
    assert len(calls) == 1
    assert client.get(path).json()["changes"] == delta
    assert client.delete(CHAT).status_code == 204
    with connect(accounts=True) as db:
        assert not db.execute("SELECT 1 FROM pm_auth.teams_messages").fetchone()
