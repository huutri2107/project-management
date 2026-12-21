# Quản lý nộp bản vẽ

Mô tả công việc và các quyết định: [docs/tasks/README.md](docs/tasks/README.md).

## Chạy bằng Docker

1. Tạo file `.env` từ `.env.example`, điền `DATABASE_URL` bằng chuỗi **Session pooler** lấy từ nút
   Connect trên Supabase (trong mật khẩu, `#` viết là `%23`, `$` viết là `%24`).
2. Khi cài mới, đặt `WORKSPACE_DB_PASSWORD` trong `.env` với ít nhất 32 ký tự chữ và số ngẫu nhiên.
   Với hệ thống đã cài, giữ nguyên mật khẩu của cơ sở dữ liệu.
3. Chạy lệnh sau

```bash
docker compose up
```

Thêm `-d` nếu muốn chạy nền. Lệnh này tự build image nên sau khi đổi code cũng chỉ cần chạy lại nó.

Mở <http://localhost:8080/login>. Lần đầu tiên, tự đặt **Setup code**, tên đăng nhập và mật khẩu
rồi bấm **Create administrator**. Mã và mật khẩu đều cần từ 8 đến 128 ký tự, có thể dùng toàn số.
Ứng dụng chỉ kiểm tra độ dài mã khi thiết lập trên máy này và không lưu mã.
Những lần đăng nhập tiếp theo chỉ cần tên đăng nhập và mật khẩu.

Docker chỉ mở cổng 8080 trên máy này. Người sử dụng máy có thể tạo tài khoản quản trị đầu tiên.
Trước khi mở truy cập qua mạng, tắt `LOCAL_ADMIN_SETUP` và cấu hình `ADMIN_SETUP_KEY` riêng
nếu chưa tạo quản trị viên.

## Triển khai trên Render

Image Render dùng HTTPS và luôn tắt chế độ tự đặt mã của localhost. Mặc định, tài khoản
và dữ liệu của từng thành viên dùng các schema riêng trong PostgreSQL của `DATABASE_URL`.
Có thể đặt `ACCOUNTS_DATABASE_URL` để dùng PostgreSQL riêng có quyền tạo schema.

Khi khởi tạo quản trị viên đầu tiên, đặt `ADMIN_SETUP_KEY` trên Render rồi dùng mã này
tại `/login`. Nếu không đặt biến này, chủ cơ sở dữ liệu có thể cấp mã ngẫu nhiên dùng
một lần bằng cách lưu SHA-256 của mã và thời hạn vào `pm_auth.setup_code`. Mã phải được
tạo từ ít nhất 32 byte ngẫu nhiên. Ứng dụng từ chối thiết lập nếu thiếu mã hợp lệ.
Không đưa mã hoặc tệp môi trường lên GitHub.

## Tài khoản và dữ liệu

- Tài khoản quản trị sử dụng các dự án đang có trong `DATABASE_URL`. Chỉ tài khoản này có thể
  tạo, khóa hoặc mở lại tài khoản thành viên trong **Account → Manage users**.
- Mỗi thành viên có danh sách dự án riêng, ban đầu trống. Thành viên có thể đổi mật khẩu trong **Account**.
- Trong **Manage users**, **Disable** khóa đăng nhập và giữ dữ liệu. Để xóa vĩnh viễn,
  chọn **Delete**, nhập đúng tên đăng nhập của thành viên rồi chọn **Delete permanently**.
  Thao tác này thu hồi mọi phiên đăng nhập và xóa tài khoản, dự án cùng các file của thành viên
  trên máy chủ. Nếu việc xóa file gặp lỗi, máy chủ sẽ thử lại khi khởi động.
- Volume `workspace-db` lưu tài khoản và dữ liệu dự án của thành viên trên máy chạy Docker.
  Volume `app-data` lưu các file của mọi tài khoản trong thư mục riêng. Khi sao lưu hoặc chuyển máy,
  cần giữ cả hai volume và cơ sở dữ liệu gốc. Lệnh `docker compose down -v` sẽ xóa cả hai volume.
- Nếu chạy sau proxy HTTPS, đặt `SECURE_COOKIES=true`. Việc bật đăng nhập trên máy này
  không thay đổi quyền truy cập ở những bản ứng dụng khác đang dùng chung dữ liệu.

Backend tự chạy các migration trong `backend/migrations/` mỗi khi khởi động.

## Planliste gốc và các bản xuất

Khi xác nhận thêm dự án, ứng dụng lưu nguyên file Excel gốc, bản vẽ và các lần gửi trong
cùng một giao dịch PostgreSQL. Bảng `project_planlistes` thuộc vùng dữ liệu của từng tài khoản.
Mỗi lần lưu trong ứng dụng cập nhật dữ liệu dự án. Khi xuất, ứng dụng dùng mẫu gốc và dữ liệu
đã lưu để tạo file mới. PDF của một lần gửi dùng cùng nội dung với Excel của lần gửi đó.

Dự án cũ còn mẫu trên máy chủ sẽ được lưu mẫu vào PostgreSQL khi mở chi tiết, sửa bản vẽ
hoặc xuất file. Nếu thiếu mẫu, vào **Edit Planliste → Restore Planliste** và chọn đúng
file ban đầu. Ô B2 trong DOCUMENTLIST phải khớp mã dự án. Thao tác này giữ nguyên bản vẽ
và các lần gửi hiện có. Những dự án đã lưu mẫu không thể bị ghi đè qua nút này.

## Chạy khi phát triển (không Docker)

Cần `uv` và Node.js 22.22 trở lên.
Đặt `ACCOUNTS_DATABASE_URL` trỏ tới PostgreSQL riêng cho tài khoản và dự án của thành viên.
Khi chạy ngoài Docker, giữ `LOCAL_ADMIN_SETUP` tắt và dùng mã ngẫu nhiên `ADMIN_SETUP_KEY`
trong `.env` cho lần tạo quản trị viên đầu tiên.
Tài khoản kết nối cần có quyền tạo schema trong cơ sở dữ liệu đó.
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
