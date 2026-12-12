# Quản lý nộp bản vẽ

Mô tả công việc và các quyết định: [docs/tasks/README.md](docs/tasks/README.md).

## Chạy bằng Docker

1. Tạo file `.env` từ `.env.example`, điền `DATABASE_URL` bằng chuỗi **Session pooler** lấy từ nút
   Connect trên Supabase (trong mật khẩu, `#` viết là `%23`, `$` viết là `%24`).
2. Chạy:

```bash
docker compose up
```

Thêm `-d` nếu muốn chạy nền. Lệnh này tự build image nên sau khi đổi code cũng chỉ cần chạy lại nó.

Mở <http://localhost:8080>. Cuối thanh bên hiện "Database connected" khi đã kết nối được.

Backend tự chạy các migration trong `backend/migrations/` mỗi khi khởi động.

File Excel gốc đã nạp nằm trong volume `app-data`. `docker compose down` giữ lại volume này;
`docker compose down -v` xoá nó, và khi đó các dự án đã nạp không xuất được PDF nữa.
Database không lưu đường dẫn hay số dòng: file của dự án là `templates/<ProjektID>_<mã băm>.xlsm`, còn
dòng của mỗi bản vẽ được tìm theo mã ở cột `C` lúc xuất PDF.

## Chạy khi phát triển (không Docker)

Cần `uv` và Node.js 22.22 trở lên.
Không dùng `uv` thì cài thư viện backend bằng `pip install -r backend/requirements.txt` (Python 3.12+).

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

`npm run dev` chuyển `/api` sang `http://localhost:8000` (đổi bằng biến `VITE_API_PROXY_TARGET`).
Tài liệu API: `/api/docs`.
Xuất PDF cần LibreOffice nên chỉ chạy trong image Docker.

## Test

```bash
cd backend
uv run pytest
```

Test không dùng database trong `.env`. Các test cần database chỉ chạy khi đặt `TEST_DATABASE_URL`
trỏ tới một Postgres dùng tạm (test sẽ tạo và xoá bảng trong đó). Các test đọc file mẫu cần file
`P26_MZT09_U5L2-HBN_Planliste_BP_XXXX1.xlsm` trong `samples/` (không commit).

## Cấu trúc

| Vị trí | Nội dung |
|---|---|
| `backend/app/core/` | Cấu hình, kết nối database, migration, health |
| `backend/app/projects/` | Dự án và bản vẽ, đọc và nạp file Planliste |
| `backend/app/submissions/` | Lần gửi, tính index |
| `backend/app/export/` | Xuất PDF bằng LibreOffice |
| `backend/migrations/` | Migration `NNN_ten.sql` |
| `backend/tests/` | Test, chia thư mục giống `app/` |
| `frontend/src/app/` | Điểm vào, router, khung trang |
| `frontend/src/features/` | `timeline`, `submissions`, `sheet`, `projects`, `import` |
| `frontend/src/shared/` | Component, API client, hook, CSS dùng chung ([design system](frontend/README.md)) |
| `docs/` | `tasks/`, `reports/` |
| `samples/`, `tmp/` | File Excel thật; file tạm và thử nghiệm (không commit) |

### Quy tắc module

- Phụ thuộc đi một chiều: `app` → tính năng → `core` / `shared`. `core` và `shared` không import tính năng.
- Mỗi tính năng tự giữ UI, API, kiểu và CSS (backend: router, service, schemas) của nó.
- Import tính năng khác chỉ qua cổng công khai: `features/<tên>/index.ts`, hoặc `from app.<tên> import ...`
  (`__init__.py`). Trong cùng tính năng thì import thẳng module.
- Không import vòng. Hiện tại: `submissions` → `projects`; `export` → `projects`, `submissions`;
  `timeline` → `projects`, `submissions`;
  `sheet` → `projects`, `submissions`.
