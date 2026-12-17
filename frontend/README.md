# Frontend

React + Vite + TypeScript. Giao diện tiếng Anh, chỉ dùng chế độ tối với nền xám than và điểm nhấn xanh dương. Ưu tiên màn hình máy tính. CSS thuần, không dùng thư viện UI.

```
npm run dev      # /api chuyển tới http://localhost:8000 (đổi bằng VITE_API_PROXY_TARGET)
npm run build    # kiểm tra kiểu và build
```

## Trang

| Đường dẫn | Trang | Tính năng |
|---|---|---|
| `/` | Chuyển đến Project Dashboard | `projects` |
| `/timeline` | Timeline | `timeline` |
| `/lan-gui` | Submissions: mọi lần gửi | `submissions` |
| `/project-management` | Projects, có nút "Add project" | `projects` |
| `/project-management/nap-file` | Thêm dự án từ file Planliste | `import` |
| `/project-management/:projectId/bang` | Edit Planliste | `sheet` |

Liên kết cũ bắt đầu bằng `/du-an` sẽ tự chuyển sang `/project-management`.

Trên URL: `xem` (tuần/tháng/quý), `du-an` (lọc dự án, lặp được), `lan-gui` (lần gửi đang mở).

## Design system

Dùng lại class và component dưới đây trước khi viết CSS mới. CSS riêng của một tính năng đặt trong `src/features/<tên>/styles/`, import từ `index.ts` của tính năng đó. Màu, khoảng cách, bo góc lấy từ biến trong `tokens.css`. Quy tắc import giữa các thư mục xem [README gốc](../README.md#quy-tắc-module).

| File trong `src/shared/styles/` | Nội dung |
|---|---|
| `tokens.css` | Biến CSS |
| `base.css` | Phần tử HTML trần, ánh sáng nền, viền focus, giảm chuyển động |
| `components.css` | Nút, ô nhập, badge, khung, bảng, thông báo, đang tải, menu, ô tìm |
| `drawer.css` | Ngăn kéo bên phải |
| `layout.css` | Sidebar, vùng nội dung, trang danh sách |

### Màu

- Nền: `--color-bg-page` (trang), `--color-bg` (mặt thẻ, đặc), `--surface-card` (gradient của thẻ), `--surface-tint` (thẻ nổi bật ngả xanh dương), `--color-bg-board` (nền giữa các thẻ trong timeline).
- Chữ: `--color-text`, `-muted`, `-faint`. Cả ba đạt tương phản WCAG AA trên các nền trên.
- Nhấn: `--gradient-accent` (nền xanh logo của thứ đang chọn, chữ `--color-on-accent`), `--gradient-glow` (khung icon), `--color-accent` (focus, link, vạch), `--glow-soft` / `--glow-accent`.
- Status: `--status-{v,p,f}-{text,bg,line}`. V xanh dương, P vàng, F kem. Chữ cái mã luôn đi kèm, không chỉ phân biệt bằng màu.
- Cảnh báo và lỗi: `--color-warning`, `--color-danger` (mỗi loại có `-soft`, `-border`).

### Component (`src/shared/components/`)

| Component | Dùng khi |
|---|---|
| `<PageHeader title description? actions? />` | Đầu mỗi trang |
| `<EmptyState icon? title>…</EmptyState>` | Chưa có dữ liệu |
| `<StatusBadge status="V" withLabel? />` | Status `V` / `P` / `F` |
| `<DrawingCode code mark? />` | Mã bản vẽ, in đậm phần số cuối |
| `<SearchInput />` | Ô tìm, Esc để xoá |
| `<Loading />`, `<Skeleton />` | Đang tải |
| `<ErrorMessage error onRetry? />` | Lỗi |
| `<Icon name />` | Tên icon xem trong `Icon.tsx` |
| `<Drawer title … onClose />` | Ngăn kéo bên phải, kéo mép trái để đổi bề rộng |
| `<ResizeHandle variable edge min max />` | Mép kéo được để đổi bề rộng một khối, nhớ trong trình duyệt |

Ý nghĩa các mã (V/P/F, H/S, P/M/W) nằm ở `shared/lib/codes.ts`; ngày ở `shared/lib/dates.ts`.

### Class

| Class | Ý nghĩa |
|---|---|
| `<button>` | Nút phụ; thêm `.primary`, `.ghost`, `.small`, `.large`, `.icon-button` |
| `.btn` | Link trông giống nút |
| `.panel` | Thẻ |
| `.icon-tile` | Khung icon xanh bo góc |
| `.add-tile` | Ô "thêm" viền đứt |
| `.table` trong `.table-panel` | Bảng chiếm phần còn lại của trang |
| `.list-page`, `.list-toolbar` | Trang dạng danh sách |
| `.field`, `.segmented`, `.menu`, `.callout` | Ô có nhãn, nhóm lựa chọn, menu, thông báo |

## Timeline

Tự viết, không dùng thư viện (`src/features/timeline/components/`): `layout.ts` tính khoảng ngày, kích thước mốc và xếp tầng để các mốc không đè nhau; `useTimelineScroll.ts` giữ vị trí cuộn; `Timeline.tsx` ghép trục ngày (`TimelineHeader`) và mỗi dự án một hàng (`TimelineRow`). Trục ngày luôn hiện; đang tải, lỗi hay chưa có dữ liệu thì truyền qua `notice` để nằm đè lên lưới.

## Phím tắt

`N` tạo lần gửi, `T` về hôm nay, `/` tìm, `Ctrl+P` in PDF của lần gửi đang mở, `Ctrl+Enter` lưu. Trong danh sách bản vẽ: `Enter` chọn kết quả đầu, `↑↓` di chuyển, `Shift`+bấm chọn cả dải, `R` đánh dấu đã sửa.
