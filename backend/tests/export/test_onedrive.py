from io import BytesIO

import pytest
from fastapi import HTTPException
from planliste_factory import planliste_bytes
from test_hour_log import log_book

from app.core.db import connect
from app.export import onedrive

URL = "https://1drv.ms/x/s!example?e=abc"


class Reply(BytesIO):
    def __init__(self, data=b"", status=200, **headers):
        super().__init__(data)
        self.headers = headers
        self.status = status
        self.length = len(data)

    def getheader(self, key, default=None):
        return self.headers.get(key, default)


@pytest.fixture
def remote(monkeypatch):
    requests, replies = [], []

    class Connection:
        def __init__(self, host, timeout):
            self.host = host

        def request(self, method, path, headers):
            requests.append((self.host, path))

        def getresponse(self):
            return replies.pop(0)

        def close(self):
            pass

    monkeypatch.setattr(onedrive.http.client, "HTTPSConnection", Connection)
    return requests, replies


def test_only_onedrive_downloads(remote):
    requests, replies = remote
    for url in ["http://1drv.ms/x", "https://example.org/x", "https://1drv.ms:8080/a",
                "https://onedrive.live.com@example.org/test", "https://1drv.ms.evil.example/x"]:
        with pytest.raises(HTTPException):
            onedrive.download_excel(url)
    assert not requests
    replies.append(Reply(status=302, Location="https://example.org/other"))
    with pytest.raises(HTTPException):
        onedrive.download_excel(URL)
    assert requests == [("1drv.ms", "/x/s!example?e=abc&download=1")]
    too_big = Reply()
    too_big.length = onedrive.MAX_HOURS_FILE_BYTES + 1
    replies.extend([too_big, Reply(b"not Excel")])
    for status in (413, 422):
        with pytest.raises(HTTPException) as exc:
            onedrive.download_excel(URL)
        assert exc.value.status_code == status


def test_personal_link_keeps_shared_file_parameters(remote):
    requests, replies = remote
    data = log_book([])
    replies.extend([Reply(status=302, Location="https://onedrive.live.com/?id=AB%2112&authkey=1+a&web=1"),
                    Reply(data)])
    assert onedrive.download_excel(URL) == data
    assert requests[-1] == ("onedrive.live.com", "/download?id=AB%2112&authkey=1+a")


def test_link_refresh_and_unlink(database, client, remote):
    requests, replies = remote
    book = planliste_bytes({"G35": 0, "H32": "a"})
    assert client.post("/api/projects/import/confirm", files={"file": ("p.xlsx", book)}).status_code == 201
    with connect() as conn:
        conn.execute("UPDATE submissions SET additional_cost=true, extra_charge_id='NT01'")
        ids = [s["submission_id"] for s in conn.execute("SELECT submission_id FROM submissions ORDER BY versand_nr")]
    first, second = [f"/api/submissions/{sid}" for sid in ids]
    link = first + "/collecting-hours/onedrive"
    scope = first + "/bill-scope"
    assert client.get(link).json() is None

    def workbook(hours):
        return log_book([
            ["NT01", "An", "0070", "21/12/2026", hours, "Update", 1],
            ["NT01", "An", "0070", "21/12/2026", 3, "Update", 2],
            ["NT02", "An", "0070", "21/12/2026", 20, "Other", 1],
        ])

    replies.extend([
        Reply(status=302, Location="https://company.sharepoint.com/:x:/file?web=1&e=abc"),
        Reply(workbook(2)),
    ])
    saved = client.post(link, json={"url": URL})
    assert saved.status_code == 200, saved.text
    assert requests[-1] == ("company.sharepoint.com", "/:x:/file?e=abc&download=1")
    assert client.get(link).json()["url"] == URL
    assert client.get(second + "/collecting-hours/onedrive").json() is None
    assert client.get("/api/dashboard/hours").json()["nt_hours"] == 2

    replies.append(Reply(workbook(5)))
    refreshed = client.post(scope).json()
    assert refreshed == {"current": 1, "groups": [{"nr": 1, "hours": 5}, {"nr": 2, "hours": 3}]}
    assert client.get("/api/dashboard/hours").json()["nt_hours"] == 5
    replies.extend([Reply(b"login", **{"Content-Type": "text/html"}),
                    Reply(log_book([["NT02", "An", "0070", "21/12/2026", 20, "Other", 1]]))])
    assert client.post(scope).status_code == 422
    assert client.post(link, json={"url": "https://1drv.ms/x/change"}).status_code == 422
    assert client.get(link).json()["url"] == URL
    assert client.get(scope).json() == refreshed
    assert client.delete(link).status_code == 204
    assert client.get(link).json() is None
    assert client.post(scope).json() == refreshed

    replies.append(Reply(workbook(6)))
    assert client.post(link, json={"url": URL}).is_success
    assert client.post(first + "/collecting-hours", files={"file": ("local.xlsx", workbook(7))}).is_success
    assert client.get(link).json() is None
    assert client.post(scope).json()["groups"][0]["hours"] == 7
