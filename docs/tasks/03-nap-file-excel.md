# 03 — Nạp file Excel

**Phụ thuộc:** 02

## Mục tiêu

Người dùng tải lên một file Planliste. App nhận diện dự án, đọc danh sách bản vẽ và lịch sử các lần gửi, rồi lưu vào database.

## Quy tắc đọc file

Đọc sheet `DOCUMENTLIST` bằng `openpyxl` với `data_only=True`. Toạ độ chi tiết xem bảng trong [README](README.md).

1. **Dự án:** `B2` = Projekt ID, `B3` = tên, `B4` = ngày bắt đầu, `A12` = Verteiler. Báo lỗi nếu `B2` trống.
2. **Bản vẽ:** quét từ dòng 32 tới hết vùng dữ liệu.
   - Dòng có mã ở cột `C` → là bản vẽ. Lấy tên ở `A`. Số dòng chỉ dùng trong lúc đọc file và màn xem trước, không lưu vào database.
   - Dòng có chữ ở `A` nhưng `C` trống → bỏ qua (ví dụ dòng 214–223). Nếu là dòng nhóm như `R(021)01.2` thì ghi nhớ làm `section` cho các bản vẽ bên dưới.
   - Dòng nhóm đầu tiên (`R(021)01.1`) nằm ở dòng 30, **trên** dòng 32, nên phải đọc nhóm từ dòng 29 trở đi.
   - Không lấy dòng công thức đếm (dòng 277, `C` bắt đầu bằng `=`).
3. **Lịch sử gửi:** với mỗi cột từ `G` tới `AU` có giá trị ở dòng 6:
   - Tạo một `submission`: Versand Nr (dòng 6), ngày ghép từ Tag/Monat/Jahr (dòng 7–9, năm `26` → `2026`), status/format/channel (dòng 15–17).
   - Mỗi ô có giá trị trong cột đó ở các dòng bản vẽ → một `submission_item` với index đúng như trong ô (`0`, `a`, `b`, `c`).
4. Lưu lại file gốc để làm mẫu xuất PDF, ở `templates/<project_id>_<mã băm>.xlsm` trong thư mục dữ liệu (ký tự lạ đổi thành `_`; luôn đuôi `.xlsm`, kể cả file `.xlsx`). Database không lưu đường dẫn.

## Việc cần làm

- [ ] Module đọc file, tách riêng khỏi API để test được bằng file mẫu.
- [ ] Đây là **cách tạo dự án**: nạp file → xem trước → xác nhận → lưu. Chưa xác nhận thì **không ghi gì vào database**.
  - `POST /projects/import/preview` (upload file): trả về Projekt ID, tên, **số bản vẽ app đếm được**, danh sách bản vẽ (mã, tên, nhóm), số lần gửi, dòng bị bỏ qua.
  - `POST /projects/import/confirm`: lưu vào database, trong một transaction: lỗi thì không lưu gì.
- [ ] Trả về tóm tắt: Projekt ID, số bản vẽ, số lần gửi đã nạp, danh sách dòng bị bỏ qua.
- [ ] Màn hình tạo dự án ở frontend: chọn file → hiện số bản vẽ và danh sách → nút **Xác nhận** hoặc **Huỷ**.
- [ ] Báo lỗi rõ ràng khi: file không có sheet `DOCUMENTLIST`, mã bản vẽ bị trùng, ngày ở dòng 7–9 không hợp lệ.

## Tiêu chí hoàn thành (với file mẫu)

- Projekt ID `P26_MZT09_U5L2-HBN`, **190 bản vẽ**, **41 lần gửi**.
- Bản vẽ `1_R_021_5_P_237_0070` ở dòng 32 của file, có `section = R(021)01.1`.
- Lần gửi 1 có ngày 06/03/2026, status `V`, format `S`, channel `M`.
- Không có dòng 214–223 trong bảng `drawings`.

## Chưa rõ

- Nạp lại file của một dự án đã có thì làm gì: xem câu hỏi mở 3 trong [README](README.md). Trước khi có câu trả lời, app **từ chối** nạp trùng Projekt ID.
