# App quản lý nộp bản vẽ — Danh sách task

## Mục tiêu

Mỗi dự án có một file Excel Planliste (ví dụ [P26_MZT09_U5L2-HBN_Planliste_BP_XXXX1.xlsm](../../samples/P26_MZT09_U5L2-HBN_Planliste_BP_XXXX1.xlsm)). App cần:

1. Nạp file Excel, nhận diện dự án và danh sách bản vẽ (mã + tên, từ dòng 32).
2. Hiển thị timeline kiểu Notion. Người dùng tạo submission vào một ngày; app ghi ngày, trạng thái và các bản vẽ được gửi vào database.
3. **Chức năng chính:** từ một submission, bấm In để xuất PDF giống y trang `DOCUMENTLIST` của file Excel, có đủ các lần gửi từ 1 đến lần được chọn.

Ví dụ chuẩn (ảnh mẫu của chủ dự án): lần gửi 01 ngày 12/12/2026, bản vẽ `1_R_021_5_P_237_0070` → `G6=01`, `G7=12`, `G8=12`, `G9=26`, `G32=0`, và `D32` (Aktueller Index) hiện `0`.

## Đã chốt với chủ dự án

| Chủ đề | Quyết định |
|---|---|
| Công nghệ | Backend **FastAPI** (Python, uv), frontend **React** (Vite), database **Supabase Postgres** |
| Index khi gửi | Bản vẽ chưa gửi lần nào: `0`. Gửi lại thì **giữ nguyên** index gần nhất; chỉ bản vẽ người dùng đánh dấu **đã sửa** mới sang chữ kế tiếp `0` → `a` → `b` → `c`… (chữ thường, giống file) |
| Nội dung PDF lần N | Giống y file Excel, có đủ lần gửi 1 → N; mỗi ô ghi index của bản vẽ trong lần gửi đó |
| Lịch sử trong file | Nạp luôn lịch sử các lần gửi có sẵn trong cột `G:AU` |
| Quá 41 lần gửi | Chèn thêm cột gửi, giữ định dạng, mở rộng vùng in |
| Dòng có tên nhưng không có mã | Bỏ qua (ví dụ dòng 214–223) |
| Công cụ render PDF | Chủ dự án yêu cầu chọn cách tốt nhất → đề xuất ở [06](06-spike-render-pdf.md), **chốt sau khi chạy thử** |
| Đóng gói | App đóng gói thành image, chạy toàn bộ bằng **một lệnh** `docker compose up` ([08](08-dong-goi-docker.md)) |

## Bản đồ file Excel (sheet `DOCUMENTLIST`)

| Vị trí | Nội dung |
|---|---|
| `B2` / `B3` / `B4` | Projekt ID / tên dự án / ngày bắt đầu |
| `A12` | Verteiler (bên nhận), ví dụ `Ed. Züblin AG` |
| Cột `G` → `AU` | 41 cột gửi. Cột `G` = lần gửi 1, `H` = lần 2… |
| Dòng `6` / `7` / `8` / `9` | Versand Nr / Tag / Monat / Jahr (2 số, định dạng `00`) |
| Dòng `15` / `16` / `17` | Status `V`/`P`/`F` · Format `H`/`S` · Ausgabe `P`/`M`/`W` của từng lần gửi |
| Dòng `19` | Tiêu đề bảng |
| Dòng `32` → `275` | Bản vẽ: `A` tên, `C` mã, `D` index hiện tại, `E` trạng thái hiện tại, `F` khổ giấy |
| Ô giao giữa dòng bản vẽ và cột gửi | Index của bản vẽ trong lần gửi đó (`0`, `a`, `b`…) |
| `AV` / `AW` / `AX` / `AZ` | EDM-Nr / LEVEL / assign_member / FORECAST (app không lưu) |
| Dòng nhóm | Cột `A` có chữ, cột `C` trống: `R(021)01.1` (dòng 30), `R(021)01.2` (120), `R(021)02-07` (225) |
| Dòng `277` | Công thức đếm `=COUNTA(C29:C275)`, không phải bản vẽ |

Những điểm cần lưu ý trong file:
- `D32:D275` là **công thức**: `=IFERROR(LOOKUP(2,1/($G32:$AU32<>""),$G32:$AU32),"")`, tức lấy index gửi gần nhất. App không ghi vào cột `D`, nhưng khi xuất PDF phải tính lại công thức.
- Vùng in `A1:AU275`, lặp dòng 1–20 ở mỗi trang, khổ dọc, vừa 1 trang ngang (scale 31%).
- Dòng 21–24 và 27 bị ẩn. Cột `E` có định dạng có điều kiện (màu theo `P`/`F`).
- Có logo MACZT (`xl/media/image1.png`), macro VBA và một liên kết ngoài (`externalLink1`).
- Hiện có 190 bản vẽ có mã, 41 lần gửi trong lịch sử; giá trị index đang dùng: `0`, `a`, `b`, `c`.

## Thứ tự task

| # | Task | Phụ thuộc |
|---|---|---|
| 01 | [Dựng khung dự án](01-khung-du-an.md) | — |
| 02 | [Thiết kế lại database](02-database-schema.md) | 01 |
| 03 | [Nạp file Excel](03-nap-file-excel.md) | 02 |
| 04 | [API submission](04-api-submission.md) | 02 |
| 05 | [Giao diện timeline](05-giao-dien-timeline.md) | 03, 04 |
| 06 | [Thử nghiệm công cụ render PDF](06-spike-render-pdf.md) | — (làm song song được) |
| 07 | [Xuất PDF Planliste](07-xuat-pdf.md) | 03, 04, 06 |
| 08 | [Đóng gói Docker, chạy bằng một lệnh](08-dong-goi-docker.md) | 01 (khung), hoàn thiện sau 06, 07 |
| 09 | [Cấu trúc thư mục](09-cau-truc-thu-muc.md) | 01–08 |
| 10 | [Xem bảng DOCUMENTLIST trên web](10-xem-bang.md) | 04, 05 |
| 11 | [Xoá lần gửi và bản vẽ trong lần gửi](11-xoa-submission.md) | 04, 05 |
| 12 | [Xoá dự án](12-xoa-project.md) | 03 |
| 13 | [CI trên GitHub Actions](13-ci.md) | 01 |

## Đã chốt thêm ngày 12/12/2026

| # | Chủ đề | Quyết định |
|---|---|---|
| 1 | Timeline | **Một timeline chung cho mọi dự án**, có lọc theo dự án. Mỗi lần gửi là một mốc trên một ngày; một ngày có thể có nhiều lần gửi, của cùng hoặc khác dự án |
| 2 | Cột `E` | Cập nhật theo trạng thái của lần gửi mới nhất (tính tới lần đang in) có chứa bản vẽ đó |
| 3 | Nạp trùng Projekt ID | Từ chối |
| 4 | File Excel gốc | Lưu trên ổ đĩa server (Docker volume) |
| 5 | Bảng cũ trên Supabase | Đang trống (0 dòng) → xoá và tạo lại. Migration phải dừng, không xoá, nếu bảng cũ có dữ liệu |
| 6 | Sửa/xoá | Chỉ lần gửi cuối cùng của dự án ([11](11-xoa-submission.md)) |
| 7 | Đăng nhập | Chưa cần |
| 8 | Sheet `SUMMARY_…`, `FORECAST_…` | Không đụng; timeline không hiện FORECAST |
| 9 | Tên file PDF | `<ProjektID>_Versand<NN>.pdf` |
| 10 | Migration | Backend tự chạy khi khởi động, mỗi migration chỉ chạy một lần |
| 11 | Cổng | `8080` |
| 12 | Ngôn ngữ giao diện | Tiếng Anh (đổi từ tiếng Việt ngày 12/12/2026); file PDF giữ nguyên theo mẫu Excel |
| 13 | Kết nối trong Docker | Chủ dự án tự thêm `DATABASE_URL` (Session pooler) vào `.env` |
| 14 | Tạo dự án | Nạp file Excel → app đếm bản vẽ → người dùng xác nhận → lưu database |
| 15 | Sửa/xoá/cập nhật | **Để sau.** Giai đoạn này chỉ làm phần thêm vào (dự án, lần gửi). Phần xoá của quyết định số 6 đã làm ([11](11-xoa-submission.md)); xoá dự án ở [12](12-xoa-project.md); sửa vẫn để sau |
