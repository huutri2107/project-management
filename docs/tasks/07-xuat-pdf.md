# 07 — Xuất PDF Planliste (chức năng chính)

**Phụ thuộc:** 03, 04, 06

## Mục tiêu

Từ một lần gửi N của dự án, xuất PDF giống y trang `DOCUMENTLIST` của file Excel, có đủ các lần gửi **từ 1 tới N**. Mỗi ô giao giữa bản vẽ và lần gửi ghi index của bản vẽ trong lần đó.

## Cách điền (dữ liệu lấy từ database)

1. Mở file Excel gốc của dự án bằng công cụ đã chốt ở [06](06-spike-render-pdf.md). Làm trên **bản sao tạm**, không sửa file gốc.
2. Xoá trắng vùng gửi cũ: `G6:AU9`, `G15:AU17`, và các ô gửi của dòng bản vẽ.
3. Với mỗi lần gửi `k` từ 1 tới N, cột = `G` + (k − 1):
   - Dòng 6 = `k` (hiện `01`, `02`… nhờ định dạng `00` có sẵn)
   - Dòng 7 = ngày, dòng 8 = tháng, dòng 9 = năm 2 số (`2026` → `26`), lấy đúng `submission_date` trong database
   - Dòng 15 / 16 / 17 = status / format / channel
   - Với mỗi bản vẽ trong lần gửi: ô (dòng có mã bản vẽ ở cột `C` của file gốc, cột) = index (`0`, `a`, `b`…)
4. Tính lại công thức để cột `D` (Aktueller Index) hiện index mới nhất.
5. Xuất PDF theo vùng in và trả file về cho người dùng.

## Khi N > 41 (đã chốt: chèn thêm cột)

- Chèn cột mới **bên trong** vùng `G:AU`, ví dụ chèn trước cột `AU`, để công thức `$G32:$AU32` ở cột `D` tự giãn ra. Chèn sau `AU` thì công thức sẽ không tính cột mới.
- Copy định dạng của cột gửi bên cạnh (viền, dropdown, độ rộng).
- Mở rộng vùng in (`A1:AU275`) theo số cột mới.
- Các cột phụ `AV` trở đi bị đẩy sang phải; kiểm tra không có công thức nào bị hỏng.

## Việc cần làm

- [ ] Module xuất PDF, nhận `submission_id`, trả về file PDF.
- [ ] Endpoint `GET /submissions/{id}/pdf`.
- [ ] Xoá file tạm sau khi trả về.
- [ ] Báo lỗi rõ ràng nếu thiếu file gốc, hoặc mã bản vẽ không có hay nằm ở nhiều dòng trong cột `C`.

## Tiêu chí hoàn thành

- **Ca chuẩn trong ảnh:** dự án chỉ có lần gửi 01 ngày 12/12/2026 gồm bản vẽ `1_R_021_5_P_237_0070` → PDF có `G6 = 01`, `G7 = 12`, `G8 = 12`, `G9 = 26`, `G15 = V`, `G16 = S`, `G17 = M`, `G32 = 0`, `D32 = 0`, các cột gửi khác trống.
- Nạp file mẫu (41 lần gửi), in lần gửi #41 → PDF trùng với bản in từ file Excel gốc.
- In lần gửi #5 → chỉ có cột `G` tới `K`.
- Gửi lại bản vẽ đã có index `0` và đánh dấu đã sửa → ô mới ghi `a`, `D` hiện `a`. Không đánh dấu thì ô mới vẫn ghi `0`.
- Tạo lần gửi #42 → có thêm 1 cột, vùng in rộng thêm, `D` tính đúng.
- PDF có logo MACZT, dòng 1–20 lặp ở mỗi trang.

## Chưa rõ

- Có cập nhật cột `E` (Aktueller Status) không: câu hỏi mở 2.
- Tên file PDF: câu hỏi mở 9.
