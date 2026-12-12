import pytest

from app.submissions.revision import IndexExhausted, index_to_send, next_index


@pytest.mark.parametrize(
    ("current", "expected"), [(None, "0"), ("0", "a"), ("a", "b"), ("b", "c"), ("c", "d"), ("y", "z")]
)
def test_next_index(current: str | None, expected: str) -> None:
    assert next_index(current) == expected


@pytest.mark.parametrize("current", ["z", "aa", "az"])
def test_no_index_after_z(current: str) -> None:
    with pytest.raises(IndexExhausted):
        next_index(current)


@pytest.mark.parametrize(
    ("current", "revised", "expected"),
    [(None, False, "0"), (None, True, "0"), ("0", False, "0"), ("c", False, "c"), ("z", False, "z"), ("c", True, "d")],
)
def test_index_to_send(current: str | None, revised: bool, expected: str) -> None:
    assert index_to_send(current, revised) == expected
