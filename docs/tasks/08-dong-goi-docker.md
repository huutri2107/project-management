# 08 — Đóng gói Docker, chạy bằng một lệnh

**Phụ thuộc:** 01 (làm khung compose từ đầu), hoàn thiện sau 06 và 07

## Mục tiêu

Toàn bộ app được đóng gói thành image. Trên một máy chỉ cần Docker, chạy **một lệnh duy nhất** là app hoạt động đầy đủ, kể cả xuất PDF:

```bash
docker compose up
```

Không cần cài Python, Node hay LibreOffice trên máy. Chỉ cần file `.env` (tạo từ `.env.example`).

## Thành phần

**Image `backend`** (`backend/Dockerfile`)
- [ ] Python 3.12, cài thư viện bằng `uv` theo [pyproject.toml](../../backend/pyproject.toml) và `uv.lock`.
- [ ] Có sẵn công cụ render PDF đã chốt ở [06](06-spike-render-pdf.md) (dự kiến LibreOffice headless).
- [ ] Có font cần cho PDF giống Excel. Ví dụ file dùng Calibri thì cần font thay thế cùng kích thước như Carlito; kiểm tra lại trong task 06.
- [ ] Chạy bằng user không phải root.

**Image `frontend`** (`frontend/Dockerfile`)
- [ ] Build nhiều bước: Node build React → web server nhẹ phục vụ file tĩnh.
- [ ] Người dùng chỉ mở **một địa chỉ** (ví dụ `http://localhost:8080`); các request `/api` được chuyển sang backend.

**[docker-compose.yml](../../docker-compose.yml)**
- [ ] Service `backend` và `frontend`; database là Supabase nên không có service Postgres.
- [ ] Đọc cấu hình từ `.env` (`env_file`), không ghi mật khẩu vào compose hay image.
- [ ] `healthcheck` cho backend; frontend chỉ chạy khi backend đã sẵn sàng.
- [ ] `restart: unless-stopped`.
- [ ] Volume để giữ file Excel gốc nếu lưu trên ổ đĩa (tuỳ câu hỏi mở 4).

**Khác**
- [ ] `.dockerignore`: loại `.env`, `.venv`, `node_modules`, `.git`.
- [ ] Ghi vào [README.md](../../README.md): chuẩn bị `.env` rồi chạy đúng một lệnh trên.

## Lưu ý

- **Kết nối Supabase từ container:** mạng Docker mặc định không có IPv6, mà host `db.<ref>.supabase.co` chỉ có IPv6. Phải dùng chuỗi **Session pooler** trong `DATABASE_URL`.
- **Excel qua COM không dùng được trong container**, nên việc render PDF phải chạy được bằng công cụ có trong image.

## Tiêu chí hoàn thành

- Trên một máy sạch chỉ có Docker: clone repo, tạo `.env`, chạy `docker compose up` → mở trình duyệt nạp được file mẫu, tạo lần gửi và tải PDF.
- `docker compose down` rồi `up` lại → dữ liệu và file Excel gốc vẫn còn.
- Image không chứa `.env` hay mật khẩu (kiểm tra bằng `docker history` / xem layer).

## Chưa rõ

- Có tự chạy migration database khi backend khởi động không: tiện cho "một lệnh", nhưng sẽ tự sửa database Supabase. Xem câu hỏi mở 10 trong [README](README.md).
- Cổng truy cập app (ví dụ 8080): câu hỏi mở 11.
