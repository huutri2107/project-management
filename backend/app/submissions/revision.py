"""Index của bản vẽ: lần gửi đầu là `0`; gửi lại thì giữ nguyên, chỉ khi bản vẽ đã sửa mới sang `a` → `b` → … → `z`."""

from string import ascii_lowercase
from typing import Literal

IndexMode = Literal["numeric", "alphabetic"]


class IndexExhausted(Exception):
    """Index gần nhất đã ở cuối dãy, không còn chữ kế tiếp."""


def next_index(current: str | None, mode: IndexMode = "alphabetic") -> str:
    """Return the next index in the selected sequence."""
    if current is None:
        return "0"
    if mode == "numeric":
        return str(int(current) + 1) if current.isdigit() else "1"
    if current == "0" or current.isdigit():
        return "a"
    # File nạp vào có thể chứa index nhiều chữ (schema cho phép); không tự đoán chữ kế tiếp
    if len(current) == 1 and current in ascii_lowercase[:-1]:
        return ascii_lowercase[ascii_lowercase.index(current) + 1]
    raise IndexExhausted(current)


def index_to_send(current: str | None, revised: bool, mode: IndexMode = "alphabetic") -> str:
    """Index for a drawing in the new submission."""
    if current is None or revised:
        return next_index(current, mode)
    return current
