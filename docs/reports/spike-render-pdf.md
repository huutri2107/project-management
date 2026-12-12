# Kết quả thử nghiệm render PDF (task 06)

Ngày chạy: 12/12/2026. Mã nguồn và kết quả nằm trong [tmp/spikes/render-pdf/](../../tmp/spikes/render-pdf/) (chỉ có trên máy đã chạy thử, không commit).

## Đề xuất (chờ chủ dự án chốt)

**Đề xuất dùng LibreOffice headless qua UNO, chạy trong container backend**, kèm một bước hiệu chỉnh nhỏ (mục [Hiệu chỉnh](#hiệu-chỉnh-bắt-buộc-để-giống-excel)).

Sau hiệu chỉnh, so với bản in từ Microsoft Excel trên 6 ca thử:

- Cùng số trang (2), cùng mã bản vẽ trên từng trang, cùng nội dung chữ (không thiếu, không thừa từ nào).
- Toạ độ chữ lệch dưới 1 pt (khoảng 0,35 mm) ở ca gốc; lệch nhiều nhất 1,3 pt (khoảng 0,5 mm) ở ca 43 lần gửi.
- Cột `D` của 244 dòng giống hệt giá trị Excel tính, ở cả 6 ca.
- Vẫn còn vài khác biệt nhỏ nhìn thấy được khi phóng to, rõ nhất là vị trí chữ "Seite x von y". Xem [Điểm còn khác](#điểm-còn-khác).

Nó **không giống 100% từng điểm ảnh**. Nếu yêu cầu là trùng tuyệt đối thì chỉ Excel làm được, mà Excel không chạy được trong Docker ([08](../tasks/08-dong-goi-docker.md)).

## Cách thử

| Bước | Công cụ |
|---|---|
| Bản chuẩn | Microsoft Excel trên máy Windows này, điều khiển qua COM: macro tắt, `UpdateLinks=0`, chỉ mở bản sao, không lưu. [excel_reference.ps1](../../tmp/spikes/render-pdf/excel_reference.ps1) |
| Bản thử | LibreOffice 26.8.3 trong container `python:3.12-slim-trixie`, **không có mạng**, chạy bằng user thường. [lo_render.py](../../tmp/spikes/render-pdf/lo_render.py), [Dockerfile](../../tmp/spikes/render-pdf/Dockerfile) |
| Dữ liệu vào | Cả hai công cụ đọc chung [cases.json](../../tmp/spikes/render-pdf/cases.json) (danh sách ô cần ghi) nên làm y hết nhau |

| Ca | Nội dung |
|---|---|
| `example` | Ca chuẩn trong ảnh: chỉ lần gửi 01, ngày 12/12/2026, `G32 = 0` |
| `original` | File gốc, không sửa ô nào (41 lần gửi) |
| `refill41` | Xoá vùng gửi rồi điền lại 41 lần từ dữ liệu đọc ra |
| `send05` | In lần gửi #5 |
| `send42` | Lần gửi thứ 42: chèn 1 cột trước `AU` |
| `send43` | Lần gửi thứ 43: chèn 2 cột, có cả status `P` và `F` để thử màu cột `E` |

Lần gửi 42 và 43 là **dữ liệu giả** do spike tự đặt ra.

## Đối chiếu theo danh sách của task 06

| Mục | Kết quả |
|---|---|
| Logo MACZT | Có, đúng chỗ (lệch khoảng 1 pt) |
| Font | Vùng in chỉ dùng Arial (thường, đậm). Container dùng Liberation Sans, cùng kích thước chữ |
| Độ rộng cột | Khớp sau hiệu chỉnh |
| Số trang | 2 trang, khổ Letter dọc, ở cả hai |
| Ngắt trang | Trùng sau hiệu chỉnh (ví dụ ca gốc: 128 mã ở trang 1, 62 mã ở trang 2) |
| Dòng 1–20 lặp mỗi trang | Có |
| `D32` | `0` ở ca chuẩn. `a` ở `send42`, `b` ở `send43`, trống ở `send05`. Giống Excel |
| Dòng ẩn 21–24, 27 | Vẫn ẩn |
| Màu cột `E` | `P` cam, `F` xanh lá, giống Excel |
| Liên kết ngoài `externalLink1` | Không hỏi, không đứng chờ: mở file mất khoảng 0,1–0,4 giây khi container không có mạng |

## Ảnh so sánh

Trong mỗi ảnh, Excel là bản chuẩn.

### Cả trang

Ca chuẩn:

![Ca chuẩn, trang 1](../../tmp/spikes/render-pdf/screenshots/page-example-p1.png)

![Ca chuẩn, trang 2](../../tmp/spikes/render-pdf/screenshots/page-example-p2.png)

File gốc 41 lần gửi:

![File gốc, trang 1](../../tmp/spikes/render-pdf/screenshots/page-original-p1.png)

![File gốc, trang 2](../../tmp/spikes/render-pdf/screenshots/page-original-p2.png)

Lần gửi 42 (đã chèn cột):

![Lần gửi 42, trang 1](../../tmp/spikes/render-pdf/screenshots/page-send42-p1.png)

![Lần gửi 42, trang 2](../../tmp/spikes/render-pdf/screenshots/page-send42-p2.png)

### Phóng to

![Phần đầu trang, ca chuẩn](../../tmp/spikes/render-pdf/screenshots/header-example.png)

![Dòng bản vẽ đầu, ca chuẩn](../../tmp/spikes/render-pdf/screenshots/rows-example.png)

![Các cột gửi, file gốc](../../tmp/spikes/render-pdf/screenshots/right-original.png)

![Giữa trang 2: chỉ số a, b, c và ô gạch chéo](../../tmp/spikes/render-pdf/screenshots/midpage-original.png)

![Cuối trang 1: chân trang](../../tmp/spikes/render-pdf/screenshots/bottom-original.png)

![Màu cột E, lần gửi 43](../../tmp/spikes/render-pdf/screenshots/colors-send43.png)

![Cột mới chèn, lần gửi 43](../../tmp/spikes/render-pdf/screenshots/right-send43.png)

![Trang 2, lần gửi 42](../../tmp/spikes/render-pdf/screenshots/right-send42.png)

## Điểm còn khác

1. **Chân trang "Seite x von y".** Excel in đè lên dòng bản vẽ cuối của trang 1 (file đặt lề chân trang 0,3" lớn hơn lề dưới 0,25"). LibreOffice đặt chữ ngay **dưới** bảng, thấp hơn vài mm và không đè.
2. **Lệch ngang khoảng 1 pt** ở viền trái của bảng và ở logo.
3. **Khoảng đệm chữ trong ô:** Excel chừa mép trái hơi rộng hơn một chút.
4. **Độ đậm đường kẻ** có vài chỗ khác nhau khi phóng to (gạch chân "Datum Auslieferung", vài đường dọc trông đậm hoặc nhạt hơn). Một phần do cách trình xem PDF vẽ đường rất mảnh.
5. **Font nhúng** là Liberation Sans, không phải Arial: nét chữ khác rất ít, độ rộng chữ bằng nhau.
6. Khi chèn cột (42–43 lần gửi), các dòng cuối trang 1 của LibreOffice cao hơn Excel tới 1,3 pt: hệ số hiệu chỉnh được đo trên bảng 41 cột.

Chưa thử: in ra giấy, và so với Excel trên máy khác (máy chủ dự án).

## Hiệu chỉnh bắt buộc để giống Excel

Không hiệu chỉnh (`./run.sh --raw`) thì LibreOffice lệch như sau:

- **Mất chân trang.** LibreOffice tính ra chiều cao chân trang âm nên không in gì.
- Trang 1 ít hơn Excel 1 dòng (127 thay vì 128 mã).
- Các dòng đầu cao hơn khoảng 3,5%, bảng rộng hơn khoảng 0,6%.

`lo_render.py` sửa **trong bộ nhớ**, không lưu vào file:

| Sửa | Giá trị |
|---|---|
| Chiều cao dòng 1–20 | × 0,967 |
| Dòng dữ liệu (chỉ dòng đang hiện) | 4,50 mm → 4,52 mm |
| Độ rộng cột trong vùng in | × 0,994 |
| Lề trên | + 0,6 pt |
| Chân trang | đặt lại để hiện được; điểm ngắt trang chỉnh theo Excel |

Các con số này là **đo thực nghiệm**, gắn với mẫu file này và LibreOffice 26.8.3. Cần lưu ý:

- Khi nâng phiên bản LibreOffice phải chạy lại `./compare.sh` và `./sweep.sh`. Nên cố định phiên bản trong image.
- Điểm ngắt trang đúng khi tham số `BODY_BOTTOM_RESERVE` nằm trong khoảng -90 đến -15; đang đặt -55, ở giữa khoảng.
- File dự án khác có mẫu khác (font, chiều cao dòng) có thể cần đo lại. Mới có một file mẫu để thử.

## Cách làm đã chạy được (dùng lại cho task 07)

**Image** (xem [Dockerfile](../../tmp/spikes/render-pdf/Dockerfile), tầng `render`):

```dockerfile
FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-calc-nogui python3-uno \
        fonts-liberation fonts-crosextra-carlito fontconfig \
    && rm -rf /var/lib/apt/lists/*
```

**Quan trọng cho task 08:** module `uno` chỉ có trong Python hệ thống của Debian (`/usr/bin/python3`, bản 3.13), **không** import được từ Python 3.12 của app. Backend gọi script render bằng tiến trình con: `/usr/bin/python3 lo_render.py ...`. Script này không được dùng thư viện cài bằng `uv`; dữ liệu truyền vào bằng file JSON. Cách này cũng giữ cho LibreOffice bị lỗi thì API không chết theo.

**Trình tự cho mỗi lần xuất:**

1. Sao file gốc ra thư mục tạm.
2. Chạy một `soffice --headless` riêng, profile riêng, nối qua pipe UNO. Profile đặt "không bao giờ cập nhật liên kết".
3. Mở file với `Hidden=True`, `MacroExecutionMode=0` (không chạy macro), `UpdateDocMode=0` (không cập nhật liên kết).
4. Khoá giao diện, tắt tự tính lại.
5. Nếu N > 41: `Columns.insertByIndex(AU, N-41)` (chèn **trước** `AU`), rồi sao định dạng cột `AT`.
6. Xoá **chỉ nội dung** (`clearContents`, cờ 23) ở `G6:<cuối>9`, `G15:<cuối>17`, `G32:<cuối>275`. Định dạng và dropdown giữ nguyên.
7. Ghi giá trị: chỉ số `0` ghi **dạng số**, `a`/`b`/`c` ghi dạng chữ. Ghi cột `E`.
8. **Bật lại** tự tính (`enableAutomaticCalculation(True)`) rồi `calculateAll()`. Nếu quên bật lại, định dạng có điều kiện ở cột `E` không được tính lại và ô trống bị tô hồng.
9. Hiệu chỉnh kích thước và chân trang.
10. Ẩn các sheet khác, xuất bằng `calc_pdf_Export` (vùng in và dòng lặp lấy sẵn từ file).
11. Đóng, tắt `soffice`, xoá thư mục tạm.

Không dùng `openpyxl` để ghi. Task 07 có thể lấy thẳng các hàm trong `lo_render.py`; phần cần viết thêm là dựng danh sách ô từ database (xem hàm `cells_for` trong [make_cases.py](../../tmp/spikes/render-pdf/make_cases.py)). Spike chưa có: kiểm tra mã ở cột `C` khớp `excel_row`, và giới hạn thời gian chờ cho `soffice`.

## Lần gửi 42 trở đi (phần rủi ro nhất của task 07)

Kết quả giống nhau ở Excel và LibreOffice:

| Kiểm tra | 42 lần | 43 lần |
|---|---|---|
| Công thức cột `D` | `$G32:$AV32` | `$G32:$AW32` |
| Vùng in | `A1:AV275` | `A1:AW275` |
| Dropdown dòng 15–17 ở cột mới | Có | Có |
| Định dạng, độ rộng cột mới | Giống cột `AT` | Giống cột `AT` |
| Viền phải và chữ đỏ đậm | Theo cột cuối cùng | Theo cột cuối cùng |
| Số trang | 2 | 2 |
| Ngắt trang | 132 / 58 mã (cả hai) | 132 / 58 mã (cả hai) |

- Thêm cột thì bảng co lại cho vừa chiều ngang, nên trang 1 chứa nhiều dòng hơn (132 thay vì 128). Excel cũng làm vậy.
- Số lượng cột rất lớn (ví dụ 60–80 lần gửi) sẽ làm chữ nhỏ dần. **Chưa thử** quá 43.
- LibreOffice tự sao định dạng và dropdown từ cột bên trái khi chèn; script vẫn sao thêm cho chắc.
- **Phát hiện một lỗi của LibreOffice:** sau khi chèn cột, 56 công thức phụ ở cột `BA` và `BB` (ngoài vùng in) bị chỉnh sai tham chiếu, ví dụ `RIGHT(C144;4)` thành `RIGHT(A144;4)`. Không ảnh hưởng PDF vì các cột này không được in và file không được lưu lại. Cột `D` không bị. Nếu sau này cần **xuất lại file Excel** từ LibreOffice thì phải xử lý chỗ này. Chi tiết: chạy `./check_insert.sh`.

## Font

| Font trong file | Dùng ở đâu | Trong image |
|---|---|---|
| Arial (thường, đậm) | Toàn bộ vùng in | `fonts-liberation` (Liberation Sans) |
| Calibri | Theme của file; không thấy trong PDF | `fonts-crosextra-carlito` (dự phòng) |
| Consolas | Vài ô cột `AX`, ngoài vùng in | Không cài |

Chưa thử phương án cài Arial thật (gói `ttf-mscorefonts-installer`): lệnh build bị hệ thống phân quyền chặn, vì gói này tự chấp nhận giấy phép của Microsoft và tải font từ Internet. Nếu muốn thử, chủ dự án cần đồng ý trước.

## Thời gian và tài nguyên

Đo trên máy này (Docker trên Windows; đo trước bản sửa cuối cùng cho định dạng cột `E`, bản sửa không đổi các bước tốn thời gian), mỗi "request" gồm: khởi động Python và `soffice`, mở file, điền, hiệu chỉnh, xuất PDF, thoát. Mỗi ca 5 lần (`./bench.sh`):

| Ca | Nhanh nhất | Trung vị | Chậm nhất |
|---|---|---|---|
| Chỉ lần gửi 01 | 4,5 s | 5,2 s | 5,4 s |
| 41 lần gửi | 6,5 s | 6,9 s | 7,2 s |
| 43 lần gửi (chèn 2 cột) | 5,8 s | 6,8 s | 7,3 s |

- 4 yêu cầu chạy song song: tổng 8,3 s.
- Bộ nhớ: khoảng 185 MB cho một tiến trình; cả container lúc chạy 4 yêu cầu đỉnh 325 MB.
- Image thử: 813 MB, gồm cả công cụ so sánh chỉ dùng cho spike (image gốc `python:3.12-slim` 179 MB).
- Excel qua COM: 2–4 s mỗi file, để tham khảo.

**Phần hiệu chỉnh tốn khoảng 2–3 giây.** Không hiệu chỉnh, mỗi file chỉ mất 1,5–3 giây khi `soffice` đã chạy sẵn. Chưa tối ưu. Các hướng có thể thử ở task 07: giữ `soffice` chạy sẵn, hoặc bỏ hàm `describe` (chỉ dùng để báo cáo, khoảng 0,6 s).

Task 07 nên đặt giới hạn thời gian (ví dụ 60 s) và tắt tiến trình `soffice` khi quá hạn.

## Câu hỏi cho chủ dự án

1. **Chốt công cụ:** dùng LibreOffice với các khác biệt ở trên có được không?
2. **Cột `E`:** file gốc đang để `-` ở mọi bản vẽ. Quyết định đã chốt là cập nhật theo status của lần gửi mới nhất, nên in lần #41 sẽ ra `V` ở cột `E`, **khác** file gốc. Trong khi task 07 lại yêu cầu in #41 "trùng với bản in từ file Excel gốc". Chọn cái nào? Bản vẽ chưa được gửi lần nào thì để `-` (spike đang làm vậy) hay để trống?
3. **Chữ đỏ đậm ở cột cuối:** đây là định dạng cố định của cột `AU`, không tự chạy theo lần gửi mới nhất. In lần #5 thì không có cột nào đỏ. Có muốn tô đỏ cột của lần đang in không?
4. **Khổ giấy:** file đang đặt **Letter**, không phải A4. Giữ nguyên hay đổi sang A4?
5. **Ngày ở `B4`:** bản chuẩn in ra `3/6/2026` (ngày 6 tháng 3) vì máy này dùng định dạng Mỹ. Trên máy của chủ dự án Excel hiện thế nào?
6. **Chân trang:** giữ kiểu không đè lên bảng (hiện tại), hay phải đè y như Excel?
7. **Đối chiếu trên máy chủ dự án:** nên in thử một bản từ Excel của chủ dự án và so với [original.pdf](../../tmp/spikes/render-pdf/out/libreoffice-liberation/original.pdf), vì ngắt trang của Excel có thể khác theo máy in và hệ điều hành.

## Chạy lại

Trong `tmp/spikes/render-pdf/` (Git Bash, cần Docker đang chạy):

```bash
powershell.exe -File excel_reference.ps1   # bản chuẩn, chỉ trên Windows có Excel
./run.sh                                   # PDF bằng LibreOffice trong container
./run.sh --raw                             # không hiệu chỉnh, để đối chiếu
./compare.sh libreoffice-liberation        # so số trang, nội dung chữ; xuất ảnh
./crops.sh                                 # ảnh phóng to
./check_insert.sh                          # kiểm tra chèn cột
./sweep.sh                                 # khoảng an toàn của điểm ngắt trang
./bench.sh                                 # thời gian, bộ nhớ
```

`extract_data.py` và `make_cases.py` sinh ra `data.json` và `cases.json` (đã có sẵn). `out/` chứa PDF và ảnh trung gian, có dữ liệu dự án thật; cả `tmp/` đã được `.gitignore` loại ra.

| Kết quả | Đường dẫn |
|---|---|
| PDF Excel (ca chuẩn / file gốc) | [example.pdf](../../tmp/spikes/render-pdf/out/excel/example.pdf), [original.pdf](../../tmp/spikes/render-pdf/out/excel/original.pdf) |
| PDF LibreOffice (ca chuẩn / file gốc) | [example.pdf](../../tmp/spikes/render-pdf/out/libreoffice-liberation/example.pdf), [original.pdf](../../tmp/spikes/render-pdf/out/libreoffice-liberation/original.pdf) |
