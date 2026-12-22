"""Read publicly downloadable Excel workbooks. No user cookies or authentication headers."""

import http.client
import re
import time
from io import BytesIO
from urllib.parse import quote, urljoin, urlsplit
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException

MAX_HOURS_FILE_BYTES = 25 * 1024 * 1024
INVALID = "Paste a OneDrive or SharePoint HTTPS link to the Excel file."
NO_ACCESS = "OneDrive did not allow a direct download. Check the file link and download permission, or upload Excel."
TOO_LARGE = "The file is too large (maximum 25 MB)."


def _target(url: str, *, redirect: bool):
    if len(url) > 8192 or "\\" in url or any(ord(c) < 32 for c in url):
        raise HTTPException(422, INVALID)
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if (parts.scheme != "https" or parts.username is not None or parts.port not in (None, 443)
                or not re.fullmatch(r"[a-z0-9.-]+", host)):
            raise HTTPException(422, INVALID)
    except ValueError:
        raise HTTPException(422, INVALID) from None

    share = host in {"1drv.ms", "onedrive.live.com"} or host.endswith(".sharepoint.com")
    cdn = host.endswith((".files.1drv.com", ".files.1drv.live.com", ".microsoftpersonalcontent.com",
                         ".sharepointonline.com", ".storage.live.com"))
    if not share and not (redirect and cdn):
        raise HTTPException(422, NO_ACCESS if redirect else INVALID)
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
    if path == "/" and not (host == "onedrive.live.com" and query):
        raise HTTPException(422, INVALID)
    if share and not path.lower().endswith(("/download.aspx", "/download")):
        # Ask the sharing endpoint for the file rather than the Excel web preview.
        # Preserve signed parameters verbatim, including embedded '+' characters.
        args = [p for p in query.split("&") if p and p.partition("=")[0].lower() not in ("web", "download")]
        keys = {p.partition("=")[0].lower() for p in args}
        if (host == "onedrive.live.com" and path.lower() in {"/", "/view.aspx", "/edit.aspx", "/embed"}
                and keys.intersection({"resid", "id"})):
            path = "/download"
            query = "&".join(args)
        else:
            query = "&".join([*args, "download=1"])
    return host, path + ("?" + query if query else "")


def download_excel(url: str) -> bytes:
    deadline = time.monotonic() + 30
    for hop in range(7):
        host, path = _target(url, redirect=hop > 0)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        connection = http.client.HTTPSConnection(host, timeout=min(remaining, 12))
        try:
            connection.request("GET", path, headers={"User-Agent": "ProjectManagement/1.0"})
            with connection.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.getheader("Location")
                    if not location:
                        raise HTTPException(422, NO_ACCESS)
                    url = urljoin(url, location)
                    continue
                if response.status == 404:
                    raise HTTPException(422, "OneDrive could not find this file. Check the sharing link.")
                if response.status != 200 or response.getheader("Content-Type", "").lower().startswith("text/html"):
                    raise HTTPException(422, NO_ACCESS)
                if response.length is not None and response.length > MAX_HOURS_FILE_BYTES:
                    raise HTTPException(413, TOO_LARGE)
                data = bytearray()
                while chunk := response.read1(65536):
                    if time.monotonic() > deadline:
                        raise TimeoutError
                    data.extend(chunk)
                    if len(data) > MAX_HOURS_FILE_BYTES:
                        raise HTTPException(413, TOO_LARGE)
                with ZipFile(BytesIO(data)) as archive:
                    if "xl/workbook.xml" not in archive.namelist():
                        raise BadZipFile
                    if sum(item.file_size for item in archive.infolist()) > 150 * 1024 * 1024:
                        raise HTTPException(413, "The expanded workbook is too large.")
                return bytes(data)
        except BadZipFile:
            raise HTTPException(422, "OneDrive did not return an Excel file. Use a file link, not a folder or preview.") from None
        except (OSError, http.client.HTTPException, ValueError):
            raise HTTPException(502, "Could not download from OneDrive. Check the link or retry later.") from None
        finally:
            connection.close()
    raise HTTPException(422, NO_ACCESS)
