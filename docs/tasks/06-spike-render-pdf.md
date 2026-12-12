# 06 — Thử nghiệm công cụ render PDF (spike)

**Phụ thuộc:** không, làm song song được với 01–05

## Mục tiêu

Chọn cách biến file Excel đã điền thành PDF **giống y** khi in từ Excel. Chủ dự án yêu cầu chọn cách tốt nhất; kết quả task này là đề xuất kèm bằng chứng để chủ dự án chốt.

## Đề xuất ban đầu

**LibreOffice headless, điều khiển bằng Python (UNO):** mở trực tiếp file `.xlsm` gốc, ghi giá trị vào ô, tính lại công thức, xuất PDF theo vùng in có sẵn.

- Ưu điểm: chạy được trong Docker/Linux, miễn phí. Không phải lưu lại file bằng `openpyxl`, nên giữ được logo, định dạng có điều kiện và cài đặt trang in.
- Rủi ro: font và độ rộng cột có thể lệch nhẹ so với Excel.
- **Microsoft Excel qua COM** giống 100%, nhưng chỉ chạy trên Windows có cài Excel, **không chạy được trong Docker**. Vì app phải đóng gói thành image ([08](08-dong-goi-docker.md)), cách này chỉ dùng để tạo **bản chuẩn để so sánh**, không dùng trong app.
- Nếu LibreOffice lệch quá nhiều: báo chủ dự án kèm các điểm lệch, không tự chọn hướng khác.

**Không dùng `openpyxl` để ghi file mẫu:** khi mở file mẫu, `openpyxl` không đọc được logo MACZT và báo sẽ xoá phần Data Validation mở rộng. `openpyxl` chỉ dùng để **đọc** (task 03).

## Việc cần làm

- [ ] Tạo file chuẩn: mở file mẫu bằng Excel, xoá `G6:AU9`, `G15:AU17`, `G32:AU275`, điền đúng ví dụ trong ảnh (lần gửi 01, ngày 12/12/2026, `G32 = 0`), xuất PDF từ Excel.
- [ ] Làm cùng việc đó bằng LibreOffice headless qua UNO, **chạy bên trong container** (image dự kiến của backend), rồi xuất PDF.
- [ ] Xác định các font file Excel đang dùng và font thay thế cần cài vào image.
- [ ] So sánh hai PDF: logo, font, độ rộng cột, số trang, dòng 1–20 lặp lại ở mỗi trang, `D32` hiện `0`, dòng ẩn 21–24 và 27 vẫn ẩn, màu ở cột `E`.
- [ ] Kiểm tra liên kết ngoài (`externalLink1`): LibreOffice không được hỏi cập nhật link hay đứng chờ.
- [ ] Đo thời gian xuất một PDF.
- [ ] Ghi kết quả và ảnh chụp so sánh vào [docs/reports/spike-render-pdf.md](../reports/spike-render-pdf.md), **gửi chủ dự án chốt**.

## Tiêu chí hoàn thành

- Có hai PDF đặt cạnh nhau, danh sách điểm khác biệt, và quyết định của chủ dự án.
