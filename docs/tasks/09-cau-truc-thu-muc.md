# 09 — Sắp xếp lại cấu trúc thư mục

**Phụ thuộc:** 05, 07 (làm sau khi hai task này xong), làm trước 08

## Cấu trúc đã chốt (theo tính năng)

```
backend/
  app/
    core/          config, db, migrate
    projects/      router, nạp Excel, đọc Planliste
    submissions/   router, service, schemas, index
    export/        router, render PDF
  migrations/
  tests/
  Dockerfile  pyproject.toml  uv.lock
frontend/
  src/
    features/      timeline/ submissions/ import/ projects/
    shared/        components/ api/ lib/ styles/
  Dockerfile
docs/              tasks/, spike-render-pdf.md
samples/           file Excel thật (gitignore)
docker-compose.yml  README.md
```

## Việc cần làm

- [ ] Dời file theo cấu trúc trên, sửa import, Dockerfile, compose, `.dockerignore`, `.gitignore`, cấu hình test và README.
- [ ] Chuyển file Excel mẫu từ `docs/` sang `samples/` và ignore thư mục này.
- [ ] Chuyển `spikes/` vào `tmp/`; xoá `src/database/schema_init.sql` (test guard của migration tự chứa SQL bảng cũ).
- [ ] Đơn giản hoá những chỗ thừa gặp phải, không đổi hành vi.

## Tiêu chí hoàn thành

- Toàn bộ test đạt như trước khi dời; `npm run build` đạt.
- `docker compose up -d --build` chạy được, nạp file, tạo lần gửi và in PDF vẫn hoạt động.
- Không còn thư mục `src/`, `spikes/`; mọi file tạm nằm trong `tmp/`.

## Lưu ý

- Migration `001_schema.sql` đã chạy trên Supabase: giữ nguyên tên file.
- Volume chứa file Excel gốc phải giữ nguyên đường dẫn trong container.

## Gom nhóm triệt để (yêu cầu của chủ dự án: càng gom nhóm càng tốt)

Mọi file nằm trong thư mục theo tính năng; không để file rời lẫn lộn.

```
backend/tests/         core/ projects/ submissions/ export/   (giống app/)
frontend/src/
  app/                 main.tsx, router.tsx, layout
  features/<tên>/      pages/ components/ api/ styles/  (chỉ tạo thư mục có file)
  shared/              components/ api/ hooks/ lib/ styles/
docs/                  tasks/ reports/
```

- Thư mục gốc chỉ còn: `backend/`, `frontend/`, `docs/`, `samples/`, `docker-compose.yml`, `README.md`, `LICENSE` và các file cấu hình ẩn.
- Không tạo thư mục rỗng hay thư mục chỉ để bọc một thư mục khác.

## File tạm và chất lượng code

- **Một chỗ duy nhất cho file tạm: `tmp/`** (đã ignore). Thử nghiệm, ảnh chụp, PDF in thử, output Playwright, script dùng một lần đều vào đó. Không để rải rác ở chỗ khác.
- Code trong `backend/` và `frontend/` phải sạch, đạt chuẩn production: không code thử, không code chết, không phụ thuộc gì vào `tmp/`.

## Module hoá (yêu cầu của chủ dự án)

- Mỗi thư mục tính năng là một module (frontend và backend), tự chứa phần giao diện/API/style hoặc router/service/schemas của nó.
- Module khác chỉ dùng qua cửa chính (`features/<tên>/index.ts`, package của backend), không import sâu vào bên trong.
- Chiều phụ thuộc: `app` → `features` → `shared`/`core`. `shared`/`core` không import tính năng. Không import vòng.
- Giữ nhẹ: không thêm DI, registry hay lớp trung gian.
