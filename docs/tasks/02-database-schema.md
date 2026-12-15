# 02 — Thiết kế lại database

**Phụ thuộc:** 01

## Mục tiêu

Schema phản ánh đúng mô hình của file Excel. Một lần gửi (Versand) gồm **nhiều bản vẽ**, mỗi bản vẽ mang một index riêng.

Schema cũ (`schema_init.sql`, đã xoá ở [09](09-cau-truc-thu-muc.md)) lưu `submissions` theo từng bản vẽ. Như vậy mỗi bản vẽ phải lặp lại ngày, trạng thái, format và kênh gửi, và không có số Versand chung.

## Bảng (đã chốt: tối thiểu)

Database chỉ lưu dữ liệu nghiệp vụ, không lưu toạ độ hay cách trình bày của file Excel. Dòng của bản vẽ được tìm theo mã ở cột `C` lúc xuất PDF; file gốc nằm trong volume dữ liệu, tên suy ra từ `project_id`.

**`projects`**
- `project_id` (PK, lấy từ `B2`, ví dụ `P26_MZT09_U5L2-HBN`), `project_name` (`B3`), `start_date` (`B4`), `recipient` (`A12`)

**`drawings`**
- `drawing_id` (PK, tăng theo thứ tự nạp nên cũng là thứ tự trong file), `project_id` (FK)
- `drawing_code` (`C`), `drawing_name` (`A`), `section` (dòng nhóm phía trên, ví dụ `R(021)01.1`)
- Ràng buộc duy nhất `(project_id, drawing_code)`

**`submissions`** (một lần gửi)
- `submission_id` (PK), `project_id` (FK), `versand_nr` (1, 2, 3…)
- `submission_date` (ngày cuối của thời gian làm việc/ngày submit), `duration_days` (thời lượng trên timeline, mặc định 1 ngày), `status` (`V`/`P`/`F`), `format` (`H`/`S`), `channel` (`P`/`M`/`W`), `additional_cost`, `overtime` (các cờ phụ phí)
- Ràng buộc duy nhất `(project_id, versand_nr)`; `CHECK` cho 3 cột mã

**`submission_items`** (bản vẽ trong lần gửi)
- `submission_id` (FK), `drawing_id` (FK), `revision_index` (`0`, `a`, `b`…)
- Khoá chính `(submission_id, drawing_id)`
- Database không ràng buộc bản vẽ và lần gửi cùng một dự án: **backend kiểm tra** (bản vẽ của dự án khác trả 422)

Bản đã chạy: [001_schema.sql](../../backend/migrations/001_schema.sql), [002_submission_duration.sql](../../backend/migrations/002_submission_duration.sql), [003_submission_date_end.sql](../../backend/migrations/003_submission_date_end.sql), [004_numeric_revision_index.sql](../../backend/migrations/004_numeric_revision_index.sql) và [005_submission_charge_flags.sql](../../backend/migrations/005_submission_charge_flags.sql), kèm index `submissions(submission_date)` cho timeline chung và bật RLS (không có policy) trên mọi bảng. Xoá lần gửi thì xoá luôn `submission_items`; không xoá được bản vẽ đã gửi, hay dự án còn bản vẽ/lần gửi.

## Việc cần làm

- [ ] Migration có đánh số trong `backend/migrations/`.
- [ ] Thêm index cho `submissions(project_id, submission_date)` để timeline truy vấn nhanh.

## Tiêu chí hoàn thành

- Migration chạy được trên một database trống.
- Không thể tạo 2 submission trùng `versand_nr` trong cùng dự án, hoặc 1 bản vẽ xuất hiện 2 lần trong cùng submission.
