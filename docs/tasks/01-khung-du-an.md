# 01 — Dựng khung dự án

**Phụ thuộc:** không

## Mục tiêu

Có bộ khung chạy được cho backend FastAPI và frontend React, kết nối được tới Supabase.

## Việc cần làm

- [ ] Thêm `.gitignore`, trong đó có `.env`, `.venv/`, `node_modules/`, `__pycache__/`, thư mục file tạm khi xuất PDF. **Làm trước tiên**, vì `.env` đang chứa mật khẩu database và chưa bị ignore.
- [ ] Đổi tên biến `SUPABASE_URL` thành `DATABASE_URL` (đây là chuỗi kết nối Postgres, không phải URL API). Mã hoá ký tự `#` trong mật khẩu thành `%23`.
- [ ] Thêm file `.env.example` (chỉ có tên biến, không có giá trị).
- [ ] Backend trong [backend/](../../backend/):
  - [ ] Thêm thư viện bằng `uv add`: `fastapi`, `uvicorn`, `psycopg[binary]`, `openpyxl`, `python-multipart`, `pydantic-settings`.
  - [ ] Endpoint `GET /health` có kiểm tra kết nối database.
- [ ] Frontend trong [frontend/](../../frontend/): React + Vite + TypeScript, gọi được `/health`.
- [ ] Dockerfile cho backend và frontend, cùng [docker-compose.yml](../../docker-compose.yml) bản đầu tiên, theo yêu cầu ở [08](08-dong-goi-docker.md). Làm ngay từ đầu để mọi task sau đều chạy được trong Docker.

## Tiêu chí hoàn thành

- `git status` không còn hiện `.env`.
- `docker compose up -d --build` chạy được; trang frontend hiện trạng thái kết nối database là OK.

## Lưu ý

- Chạy trong Docker có thể không kết nối được tới `db.<ref>.supabase.co`, vì host này chỉ có địa chỉ IPv6. Khi đó dùng chuỗi **Session pooler** lấy từ nút Connect trên Supabase.
