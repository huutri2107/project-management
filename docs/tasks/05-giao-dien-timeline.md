# 05 — Giao diện timeline

**Phụ thuộc:** 03, 04

## Mục tiêu

Màn hình timeline giống Notion cho từng dự án. Người dùng thấy các lần gửi theo ngày, tạo lần gửi mới và in PDF từ một lần gửi.

> **Đã chốt:** một timeline chung cho **mọi dự án**, lọc được theo dự án. Mỗi lần gửi là một thanh bắt đầu ở ngày gửi, thời lượng mặc định 1 ngày và kéo được mép phải để đổi từ 1–365 ngày lịch. Các thanh cùng dự án tự xếp tầng, không che nhau.

## Đã chốt khi làm giao diện (thay các mục cũ bên dưới nếu khác)

- Thanh bên có đúng 4 mục: **Submissions**, **Projects**, **Drawings**, **Timeline**. Timeline là trang chủ.
- Không có mục "Nạp file Excel": thêm dự án bằng nút **Add project** (trang Projects, ô viền đứt trên timeline), vẫn xem trước rồi mới xác nhận.
- **Submissions** (`/lan-gui`): bảng mọi lần gửi, mới nhất trước, lọc theo dự án, mở chi tiết, in PDF ngay trên dòng.
- **Drawings** (`/ban-ve`): bảng mọi bản vẽ, tìm theo mã/tên, lọc theo dự án, chỉ đọc. API: `GET /drawings`.
- Cả app dùng tiếng Anh. Giao diện tối, nhấn xanh ngọc (xem [frontend/README.md](../../frontend/README.md)).
- Timeline **luôn hiện trục ngày**, kể cả khi đang tải, lỗi hay chưa có dữ liệu. Mỗi dự án một hàng.
- Trên form, bản vẽ đã gửi giữ nguyên index trừ khi bật **Revised** ([04](04-api-submission.md)).

## Màn hình

**Danh sách dự án**
- [ ] Các dự án đã nạp: Projekt ID, tên, số bản vẽ, lần gửi gần nhất.
- [ ] Nút "Add project" (dùng màn hình nạp file của [03](03-nap-file-excel.md)).

**Timeline chung (mọi dự án)**
- [ ] Trục ngang là ngày, có chế độ xem tuần / tháng / quý, nút "Hôm nay", cuộn ngang.
- [ ] Lọc theo một hoặc nhiều dự án.
- [ ] Mỗi lần gửi là một thanh từ ngày bắt đầu đến ngày submit; `submission_date` là ngày cuối. Độ dài biểu thị `duration_days`; kéo mép phải hoặc dùng phím mũi tên để đổi thời lượng trong khi giữ nguyên ngày bắt đầu. Thanh hiện `#Versand Nr`, status (`V`/`P`/`F` có màu); tooltip hiện khoảng làm việc và ngày submit.
- [ ] Bấm vào một ngày trống → mở form tạo lần gửi với ngày đó, chọn dự án trước rồi chọn bản vẽ.
- [ ] Bấm vào một mốc → mở chi tiết lần gửi.

**Form tạo lần gửi**
- [ ] Ngày gửi, status, format, channel.
- [ ] Chọn bản vẽ: danh sách nhóm theo `section`, có ô tìm theo mã/tên, chọn cả nhóm một lần.
- [ ] Hiện index mỗi bản vẽ: đang có, và index sẽ nhận nếu đánh dấu đã sửa (API `next-index`).
- [ ] Lưu → mốc mới xuất hiện trên timeline.

**Chi tiết lần gửi**
- [ ] Versand Nr, ngày, status/format/channel, danh sách bản vẽ kèm index.
- [ ] **Nút In PDF**: gọi API của [07](07-xuat-pdf.md), tải file về. PDF có đủ các lần gửi từ 1 tới lần đang xem.
- Sửa/xoá: **để sau**, chưa làm.

## Tiêu chí hoàn thành

- Với dữ liệu nạp từ file mẫu, timeline hiện 41 mốc từ 06/03/2026.
- Tạo lần gửi ngày 12/12/2026 cho bản vẽ `…_0070` → mốc `#42` hiện đúng ngày; chi tiết hiện index của bản vẽ đó.
- Bấm In ở lần gửi `#5` → PDF chỉ có lần gửi 1–5.

## Ghi chú

- Không hiện ngày FORECAST.
- Giao diện tiếng Anh.
