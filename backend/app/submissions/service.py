"""Truy vấn và quy tắc của lần gửi (task 04)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

from fastapi import HTTPException

from app.core.db import Connection
from app.projects import drawings_with_current_index, project_not_found
from app.submissions.revision import IndexExhausted, index_to_send, next_index
from app.submissions.schemas import SubmissionCreate

_SUBMISSIONS = """
SELECT s.submission_id, s.project_id, p.project_name, s.versand_nr, s.submission_date,
       s.duration_days, s.status, s.format, s.channel,
       (SELECT count(*) FROM submission_items i WHERE i.submission_id = s.submission_id) AS drawing_count
FROM submissions s
JOIN projects p USING (project_id)
"""


def with_next_index(drawings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Thêm `next_index` vào từng bản vẽ; None nếu bản vẽ đã hết chữ."""
    result = []
    for drawing in drawings:
        try:
            following = next_index(drawing["current_index"])
        except IndexExhausted:
            following = None
        result.append(drawing | {"next_index": following})
    return result


def indexes_to_send(drawings: list[dict[str, Any]], revised_ids: set[int]) -> dict[int, str]:
    """Index của từng bản vẽ trong lần gửi mới; 409 nếu bản vẽ cần sửa đã hết chữ."""
    result, exhausted = {}, []
    for drawing in drawings:
        try:
            result[drawing["drawing_id"]] = index_to_send(
                drawing["current_index"], drawing["drawing_id"] in revised_ids
            )
        except IndexExhausted:
            exhausted.append(f"{drawing['drawing_code']} (currently '{drawing['current_index']}')")
    if exhausted:
        raise HTTPException(409, f"No index left after 'z' for drawings: {', '.join(exhausted)}.")
    return result


def next_versand_nr(conn: Connection, project_id: str) -> int:
    return conn.execute(
        "SELECT coalesce(max(versand_nr), 0) + 1 AS nr FROM submissions WHERE project_id = %s", (project_id,)
    ).fetchone()["nr"]


def list_submissions(
    conn: Connection,
    project_ids: list[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    order_by: str = "s.submission_date, s.project_id, s.versand_nr",
) -> list[dict[str, Any]]:
    """`order_by` chỉ nhận chuỗi cố định trong code, không lấy từ request."""
    conditions, params = [], {}
    if project_ids:
        conditions.append("s.project_id = ANY(%(project_ids)s)")
        params["project_ids"] = project_ids
    if date_from:
        conditions.append("s.submission_date >= %(date_from)s")
        params["date_from"] = date_from
    if date_to:
        conditions.append("s.submission_date <= %(date_to)s")
        params["date_to"] = date_to
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return conn.execute(f"{_SUBMISSIONS} {where} ORDER BY {order_by}", params).fetchall()


def list_project_items(conn: Connection, project_id: str) -> list[dict[str, Any]]:
    """Mọi ô của bảng DOCUMENTLIST: bản vẽ nào đi trong lần gửi nào, với index gì."""
    return conn.execute(
        "SELECT i.submission_id, i.drawing_id, i.revision_index"
        " FROM submission_items i JOIN submissions s USING (submission_id)"
        " WHERE s.project_id = %s ORDER BY i.submission_id, i.drawing_id",
        (project_id,),
    ).fetchall()


def submission_not_found(submission_id: int) -> HTTPException:
    return HTTPException(404, f"Submission {submission_id} was not found.")


def get_submission(conn: Connection, submission_id: int) -> dict[str, Any]:
    """Một lần gửi kèm danh sách bản vẽ và index."""
    submission = conn.execute(f"{_SUBMISSIONS} WHERE s.submission_id = %s", (submission_id,)).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    drawings = conn.execute(
        "SELECT d.drawing_id, d.drawing_code, d.drawing_name, d.section, i.revision_index"
        " FROM submission_items i JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE i.submission_id = %s ORDER BY d.drawing_id",
        (submission_id,),
    ).fetchall()
    return submission | {"drawings": drawings}


def update_submission_duration(
    conn: Connection, submission_id: int, duration_days: int
) -> dict[str, Any]:
    updated = conn.execute(
        "UPDATE submissions SET duration_days = %s WHERE submission_id = %s RETURNING submission_id",
        (duration_days, submission_id),
    ).fetchone()
    if updated is None:
        raise submission_not_found(submission_id)
    return conn.execute(
        f"{_SUBMISSIONS} WHERE s.submission_id = %s", (submission_id,)
    ).fetchone()


def _lock_project(conn: Connection, project_id: str) -> bool:
    """Khoá dòng dự án: tạo và xoá lần gửi của cùng dự án chạy lần lượt, nên Versand Nr và index
    luôn tính trên dữ liệu đã commit. NO KEY không chặn kiểm tra khoá ngoại. False nếu không có dự án.
    """
    query = "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE"
    return conn.execute(query, (project_id,)).fetchone() is not None


@contextmanager
def _changing_latest(conn: Connection, submission_id: int) -> Iterator[None]:
    """Transaction để xoá trong một lần gửi. Chỉ lần mới nhất của dự án được xoá (409), nên Versand Nr
    không bị lủng và index của bản vẽ quay về đúng như trước lần đó.
    """
    with conn.transaction():
        query = "SELECT project_id, versand_nr FROM submissions WHERE submission_id = %s"
        found = conn.execute(query, (submission_id,)).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        # Đọc lại sau khi đã khoá: trong lúc chờ, lần gửi có thể đã bị xoá hoặc không còn là mới nhất
        if conn.execute(query, (submission_id,)).fetchone() is None:
            raise submission_not_found(submission_id)
        latest_nr = next_versand_nr(conn, found["project_id"]) - 1
        if found["versand_nr"] != latest_nr:
            raise HTTPException(409, f"Only the latest submission of this project (#{latest_nr}) can be deleted.")
        yield


def delete_submission(conn: Connection, submission_id: int) -> None:
    with _changing_latest(conn, submission_id):
        # submission_items xoá theo (ON DELETE CASCADE)
        conn.execute("DELETE FROM submissions WHERE submission_id = %s", (submission_id,))


def delete_item(conn: Connection, submission_id: int, drawing_id: int) -> None:
    """Gỡ một bản vẽ khỏi lần gửi; gỡ bản vẽ cuối cùng thì xoá luôn lần gửi."""
    with _changing_latest(conn, submission_id):
        removed = conn.execute(
            "DELETE FROM submission_items WHERE submission_id = %s AND drawing_id = %s",
            (submission_id, drawing_id),
        )
        if removed.rowcount == 0:
            raise HTTPException(404, f"Drawing {drawing_id} is not in submission {submission_id}.")
        conn.execute(
            "DELETE FROM submissions s WHERE s.submission_id = %s"
            " AND NOT EXISTS (SELECT 1 FROM submission_items i WHERE i.submission_id = s.submission_id)",
            (submission_id,),
        )


def create_submission(conn: Connection, project_id: str, data: SubmissionCreate) -> dict[str, Any]:
    # Transaction riêng, commit ngay ở cuối khối: khoá được nhả trong chính thread đang giữ nó,
    # không phải chờ FastAPI dọn dependency.
    with conn.transaction():
        if not _lock_project(conn, project_id):
            raise project_not_found(project_id)

        drawings = drawings_with_current_index(conn, project_id, data.drawing_ids)
        indexes = indexes_to_send(drawings, set(data.revised_ids))
        submission_id = conn.execute(
            "INSERT INTO submissions"
            " (project_id, versand_nr, submission_date, status, format, channel)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING submission_id",
            (
                project_id,
                next_versand_nr(conn, project_id),
                data.submission_date,
                data.status,
                data.format,
                data.channel,
            ),
        ).fetchone()["submission_id"]
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO submission_items (submission_id, drawing_id, revision_index) VALUES (%s, %s, %s)",
                [(submission_id, drawing_id, index) for drawing_id, index in indexes.items()],
            )
        return get_submission(conn, submission_id)
