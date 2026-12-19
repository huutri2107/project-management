"""Cấu hình đọc từ biến môi trường, hoặc từ file `.env` ở thư mục gốc khi chạy ngoài Docker."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> backend/ (trong image là /app)
BACKEND_DIR = Path(__file__).resolve().parents[2]
# Thư mục gốc repo, chỉ có ý nghĩa khi chạy ngoài Docker
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    # SecretStr để mật khẩu không lọt vào log hay repr
    database_url: SecretStr = SecretStr("")
    accounts_database_url: SecretStr = SecretStr("")
    admin_setup_key: SecretStr = SecretStr("")
    local_admin_setup: bool = False
    secure_cookies: bool = False
    # Nơi lưu file Excel gốc (trong Docker là volume /app/data)
    data_dir: Path = BACKEND_DIR / "data"
    migrations_dir: Path = BACKEND_DIR / "migrations"
    # Thư mục frontend đã build (chỉ đặt khi gộp chung 1 container như Render)
    static_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
