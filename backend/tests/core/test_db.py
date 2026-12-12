import traceback

import pytest

from app.core.config import get_settings
from app.core.db import DatabaseUnavailable, connect


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://user:S3cretPass@127.0.0.1:1/db",  # không ai nghe
        "postgresql://user:S3cretPass%zz@127.0.0.1:1/db",  # mã hoá sai
        "postgresql://user:S3cretPass word@127.0.0.1:1/db",  # có dấu cách
        "",
    ],
)
def test_connect_error_does_not_leak_password(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()

    with pytest.raises(DatabaseUnavailable) as error:
        connect()

    printed = "".join(traceback.format_exception(error.value))
    assert "S3cretPass" not in printed
    assert "S3cretPass" not in repr(get_settings())
