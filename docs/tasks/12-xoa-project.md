# 12 — Xoá dự án

**Phụ thuộc:** 03 · **Trạng thái:** xong

Ở mục **Projects**, nút thùng rác trên thẻ dự án. Xác nhận hai lần: bước 1 xem sẽ mất những gì, bước 2 gõ
đúng chữ `delete`.

Xoá bản vẽ, lịch sử gửi và file Excel đã lưu; không hoàn tác được. Nạp lại file Excel sẽ tạo dự án mới chỉ
với lịch sử có trong file (các lần gửi tạo trong app không quay lại).

API: `DELETE /api/projects/{id}`.
