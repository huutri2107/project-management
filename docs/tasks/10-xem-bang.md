# 10 — Xem bảng DOCUMENTLIST trên web

**Phụ thuộc:** 04, 05 · **Trạng thái:** xong

Ở mục **Projects**, nút **View sheet** mở bảng của dự án như hiện tại (`/du-an/<ProjektID>/bang`), chỉ để xem.

- Dòng đầu: Versand Nr, ngày, tháng, năm, Status, Format, Channel của từng lần gửi.
- Mỗi dòng: tên, mã, index hiện tại, status hiện tại, rồi index ở từng lần gửi; chia nhóm theo section.
- Phần đầu và cột bên trái đứng yên khi cuộn; mở ra ở lần gửi mới nhất. Bấm số Versand Nr để mở lần gửi đó.
- Dữ liệu lấy từ database, nên không có cột Größe, màu nền dòng và logo của file Excel (database không lưu).

API thêm: `GET /api/projects/{id}/submission-items`.
