# Build context là thư mục backend/ (xem docker-compose.yml)
FROM python:3.12-slim-trixie

# LibreOffice để xuất PDF, chạy bằng Python hệ thống (/usr/bin/python3, có module uno).
# Phiên bản cố định: phần hiệu chỉnh trong app/export/render_planliste.py được đo trên nó. Lấy từ
# snapshot.debian.org để vẫn build được sau khi Debian thay bản mới.
# Font thay Arial (Liberation) và Calibri (Carlito) có cùng độ rộng chữ.
RUN echo 'deb [check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.pgp] http://snapshot.debian.org/archive/debian-security/20261201T000000Z trixie-security main' \
        > /etc/apt/sources.list.d/libreoffice.list \
    && printf 'Package: src:libreoffice\nPin: version 4:26.8.3.1-0+deb13u1\nPin-Priority: 1001\n' \
        > /etc/apt/preferences.d/libreoffice \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        libreoffice-calc-nogui python3-uno fonts-liberation fonts-crosextra-carlito fontconfig \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.10.4 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

# Cùng cấu trúc với backend/ trong repo, app tự tìm ra migrations/ và data/
COPY migrations ./migrations
COPY app ./app

# Có thư mục home để LibreOffice chạy tay trong container không báo lỗi quyền (dconf)
RUN useradd --system --create-home --uid 10001 app && mkdir /app/data && chown app /app/data
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
