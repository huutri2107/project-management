"""Index của bản vẽ: lần gửi đầu là `0`; gửi lại thì giữ nguyên, chỉ khi bản vẽ đã sửa mới sang `a` → `b` → … → `z`."""

from string import ascii_lowercase


class IndexExhausted(Exception):
    """Index gần nhất đã ở cuối dãy, không còn chữ kế tiếp."""


def next_index(current: str | None) -> str:
    """Index kế tiếp; `current` là index ở lần gửi gần nhất (None nếu chưa gửi lần nào)."""
    if current is None:
        return "0"
    if current == "0":
        return "a"
    # File nạp vào có thể chứa index nhiều chữ (schema cho phép); không tự đoán chữ kế tiếp
    if len(current) == 1 and current in ascii_lowercase[:-1]:
        return ascii_lowercase[ascii_lowercase.index(current) + 1]
    raise IndexExhausted(current)


def index_to_send(current: str | None, revised: bool) -> str:
    """Index ghi vào lần gửi mới. Bản vẽ chưa gửi lần nào luôn nhận `0`, có đánh dấu sửa hay không."""
    if current is None or revised:
        return next_index(current)
    return current
