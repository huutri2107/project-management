# 04 — API submission

**Phụ thuộc:** 02

## Mục tiêu

Tạo, xem và xoá các lần gửi; cho phép cập nhật thời lượng hiển thị trên timeline. App tự đánh số Versand Nr và tính index cho từng bản vẽ.

## Quy tắc

- **Versand Nr:** lần gửi mới = số lớn nhất hiện có của dự án + 1. File mẫu đã có 41 lần nên lần tạo đầu tiên trong app là **42**.
- **Index của bản vẽ trong lần gửi:**
  - Bản vẽ chưa gửi lần nào → `0` (kể cả khi bị đánh dấu đã sửa).
  - Đã gửi rồi → **giữ nguyên** index của lần gần nhất. Gửi lại không làm tăng index; trong file thật cùng một index được gửi nhiều lần.
  - Chỉ bản vẽ được tick tăng index (`revised_ids`) mới nhận index kế tiếp theo chế độ đã chọn: số (`0` → `1` → `2`…) hoặc chữ (`0` → `a` → `b`…).
  - Đã ở `z` thì không sửa tiếp được: tạo lần gửi có đánh dấu sửa bản vẽ đó trả 409; gửi lại không sửa vẫn được.
  - "Lần gần nhất" tính theo **thứ tự Versand Nr**, không theo ngày tạo bản ghi.
- **Bắt buộc:** ngày gửi, status (`V`/`P`/`F`), format (`H`/`S`), channel (`P`/`M`/`W`), ít nhất 1 bản vẽ.
- Mặc định của form: status `V`, format `S`, channel `M` (giống file mẫu). Người dùng sửa được.

## Endpoint

- [ ] `GET /projects`, `GET /projects/{id}`: thông tin dự án và danh sách bản vẽ (theo thứ tự trong file, nên các `section` nằm liền nhau).
- [ ] `GET /submissions?from=&to=&project_id=…`: các lần gửi của mọi dự án, cho timeline chung.
- [ ] `GET /projects/{id}/submissions`: các lần gửi, có số bản vẽ trong mỗi lần.
- [ ] `GET /submissions/{id}`: chi tiết, gồm danh sách bản vẽ và index.
- [ ] `PATCH /submissions/{id}/duration`: cập nhật `duration_days` (1–365 ngày), giữ nguyên ngày bắt đầu làm việc và cập nhật `submission_date` theo ngày kết thúc mới.
- [ ] `POST /projects/{id}/submissions`: tạo lần gửi; nhận `drawing_ids` và `revised_ids` (tập con của `drawing_ids`, mặc định rỗng); trả về Versand Nr và index đã tính.
- [ ] `GET /projects/{id}/drawings/next-index?drawing_ids=…`: trả `current_index` và `next_index` (index nhận được nếu đánh dấu đã sửa; `null` khi đã hết chữ), để form hiện cả hai.

## Để sau

Sửa thông tin nghiệp vụ của lần gửi, dự án, bản vẽ và nạp lại file: chủ dự án bảo làm sau. **Chưa làm trong task này.**

## Tiêu chí hoàn thành

- Test: bản vẽ chưa gửi → `0`; gửi lại → vẫn `0`; gửi lại có đánh dấu đã sửa → `a`.
- Test với dữ liệu nạp từ file mẫu: bản vẽ có index cuối là `c` → gửi lại vẫn `c`, đánh dấu đã sửa → `d`.
- Hai request tạo submission cùng lúc không tạo ra trùng Versand Nr.
