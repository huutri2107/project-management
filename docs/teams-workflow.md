# Cấu hình cập nhật thông báo trong Teams Group Chat

## Bạn dùng tính năng nào?

* **Account → Teams Notification Template → Edit Template** áp dụng một mẫu cho tất cả dự án của tài khoản hiện tại. Dòng đầu là tiêu đề. Mẫu cũ vẫn giữ nguyên trong tin đã gửi. Chỉ thêm `{note}` nếu muốn chia sẻ cả ghi chú với các nhóm.
* **Save submission** hoặc **Ctrl+Enter** chỉ lưu. Sau khi lưu thành công, bấm **Teams Notify** ở góc dưới bên trái bảng chi tiết để gửi vào nhóm của dự án.
* Sau khi sửa và lưu Submission, bấm **Update Message** để đăng một tin mới vào cùng nhóm. App thêm `#Update 01 !!!` vào cuối Subject trong tin, giữ nguyên Subject trong app và tô đỏ các thay đổi so với thông báo ban đầu. Lần 02 so với lần 01. Mỗi Submission có số Update riêng trong nhóm. Lưu nhiều lần không tăng số. Nếu mẫu thiếu Subject, app thêm dòng Subject chứa số Update ở cuối.
* Bấm **▾** cạnh **Update Message** để xem các phần tô đỏ. **Copy update** sao chép nội dung và giữ nguyên mốc so sánh. App chỉ ghi nhận mốc mới khi Workflow chấp nhận yêu cầu. Khi Workflow trả HTTP 202, bạn vẫn cần kiểm tra trong Teams để biết tin đã hiển thị hay chưa.

## Cách nhận biết thay đổi

* Với tin cũ chưa có dữ liệu để so sánh, chọn **▾ → Track from now** trước khi chỉnh sửa. Thao tác này lấy Submission đang lưu làm mốc và không gửi tin. App chỉ nhận biết được các thay đổi sau mốc này.
* Để hiện hạn gửi, mã bản vẽ kèm Index và ghi chú, thêm `{date}`, `{indexes}` và `{note}` vào mẫu trước lần gửi đầu tiên. App chỉ chia sẻ ghi chú và ID Extra charges khi mẫu ban đầu và mẫu hiện tại đều cho phép.
* Khi đổi hạn gửi, chỉ ngày mới được tô đỏ. Bản vẽ thêm mới có cả dòng màu đỏ. Khi chỉ đổi Index, chỉ phần Index đổi màu. Dòng **Removed drawing** ở cuối cho biết mã bản vẽ đã gỡ.
* **Update Message** sử dụng cùng cách gửi như **Teams Notify**. Mẫu chỉ tag cá nhân qua `{mentions}` dùng email đã cấu hình, không cần đọc danh sách thành viên. Mẫu có `{everyone}` vẫn cần cấu hình riêng như khi gửi ban đầu.

## Tự động tag theo Team

1. Mở **Account → Teams Notification Template → Edit Template**. Chèn trường `{mentions}` trên một dòng riêng dưới `{teams}`.
2. Trong **Auto-mention by team**, bấm **+ Add person**. Nhập tên hiển thị riêng và tên đăng nhập Microsoft (UPN) của thành viên trong nhóm chat. Đánh dấu các Team người đó phụ trách. Có thể thêm nhiều người cho cùng một Team.
3. Bấm **Save template**. Cấu hình dùng chung cho các dự án của tài khoản này.
4. Mở Submission đã lưu, kiểm tra các tên cạnh **Teams Notify** rồi bấm nút để gửi. Mỗi người chỉ xuất hiện một lần trong `{mentions}` dù có nhiều Team trùng khớp. Khi không có người phù hợp, app bỏ dòng này.

Gỡ trường `{mentions}` khỏi mẫu để tắt tự động tag và giữ danh sách đã lưu. Tin cũ không tự thay đổi.

## Tag toàn bộ Group Chat bằng `{everyone}`

Mở **Account → Edit Template**. Đặt `{everyone}` trên một dòng riêng. Để hiển thị người phụ trách, thêm `{mentions}`. Ví dụ một mẫu chung cho các dự án

```text
New submission #{number}
Phụ trách: {mentions}
{everyone}
```

Khi bấm **Teams Notify**, app yêu cầu đăng một tin với các tên phụ trách và một tag **Everyone** cho cả nhóm. Nếu chưa gán người phụ trách, app bỏ dòng **Phụ trách**. Thành viên được gán vẫn thuộc phạm vi thông báo cả nhóm. Teams quyết định cách hiển thị và thông báo trên thiết bị.

| Trường dùng trong mẫu | Nhánh cần thiết trong Workflow |
|---|---|
| Chỉ `{everyone}` | `createEveryone` gửi bằng Microsoft Graph, không cần tải danh sách thành viên |
| Cả `{mentions}` và `{everyone}` | `members` để tra ID người phụ trách rồi `createEveryone` để đăng một tin |
| Chỉ `{mentions}` hoặc không có trường tag | `create` gửi thẻ như trước |

Nếu Workflow cũ chỉ có **Send webhook alerts to a chat**, cần cấu hình flow HTTP như bên dưới trước khi dùng `{everyone}`. Không có bước dự phòng đăng danh sách thành viên. Nếu app chưa xác nhận được tag, xem tin trong Teams và lịch sử chạy flow trước khi thử lại.

**Quyền riêng tư.** Người có URL ký hợp lệ của flow có thể yêu cầu đăng tin bằng kết nối của bạn và lấy dữ liệu thành viên nếu bạn bật nhánh `members`. Chỉ bật trong phạm vi được công ty cho phép. Dùng URL mới nếu URL cũ đã được chia sẻ. Nhánh `members` cần `email` để đối chiếu tên đăng nhập Microsoft đã lưu. Khi hai giá trị khác nhau, trả thêm `userPrincipalName` từ hồ sơ Microsoft. App ưu tiên trường này và dừng nếu không xác định được chính xác một người cho mỗi tài khoản đã chọn.

## Trường bản vẽ và chi phí trong mẫu

| Trường | Thông tin của Submission |
|---|---|
| `{drawings}` | Số lượng bản vẽ |
| `{drawing_codes}` | Chỉ mã bản vẽ, mỗi mã một dòng |
| `{drawing_list}` | Mã và tên, mỗi bản vẽ một dòng |
| `{indexes}` | Mã bản vẽ và Index tại lần gửi này |
| `{drawing_list_with_index}` | Mã, tên và Index cùng một dòng |
| `{extra_charge_id}` | ID Extra charges nếu đã nhập |

App bỏ cả dòng nếu mọi trường trên dòng đó đều trống. Khi đặt nhiều trường trên một dòng, dùng dấu `·` hoặc `|` giữa các mục để app bỏ riêng mục trống cùng nhãn của nó. Index `0` vẫn được hiển thị.

Chỉ chèn ID Extra charges khi bạn muốn chia sẻ mã này với nhóm. Nếu tin vượt quá 5.000 ký tự, app báo lỗi trước khi gửi. Bạn có thể rút gọn danh sách bằng cách dùng `{indexes}` hoặc chỉ gửi số lượng với `{drawings}`.

## Cấu hình một lần cho mỗi nhóm

Nếu đã có flow HTTP, bổ sung nhánh cần dùng vào schema và **Switch** của flow đó. Dùng cùng tài khoản kết nối và cùng Group Chat cho các bước liên quan.

1. Trong [Power Automate](https://make.powerautomate.com/), tạo một flow riêng với trigger **When an HTTP request is received** và **Response** đồng bộ. Dùng schema bên dưới. Trong mục chọn người được phép gọi, bản app hiện tại dùng URL HTTPS có chữ ký `sig`. Chỉ dùng tùy chọn **Anyone** nếu công ty cho phép. Người biết URL có thể gọi flow. Giữ kín URL và thay khóa nếu đã chia sẻ. Xem [xác thực của Microsoft](https://learn.microsoft.com/en-us/power-automate/oauth-authentication).
2. Chọn cố định đúng một **Group chat** cho flow và cố định tài khoản đăng. Lấy mã nhóm từ phần sau `/l/message/` trong link một tin của nhóm. Giải mã `%3A` thành `:` và `%40` thành `@`. Ví dụ giả lập là `19:example@thread.v2`. Lưu giá trị này vào biến chuỗi `GroupId`. Giữ URL đích của mọi thao tác Graph cố định theo nhóm này.
3. Thêm **Switch** trên biểu thức `triggerBody()?['operation']`. Tạo các nhánh theo bảng trên. Nhánh mặc định trả HTTP 400.
4. Từng nhánh trả **Response** dạng JSON, HTTP 200 sau khi thao tác Teams thành công. Khi lỗi, trả HTTP 4xx hoặc 5xx. Không dùng chế độ phản hồi bất đồng bộ cho cập nhật.
5. Lưu flow, lấy URL mới và nhập tại **Project Dashboard → Teams → Change chat**. Thay kết nối sẽ đặt lại lịch sử thông báo của dự án trong app. Tin trong Teams vẫn được giữ nguyên.

### Schema của trigger

```json
{
  "type": "object",
  "required": ["operation"],
  "properties": {
    "operation": {"type": "string", "enum": ["members", "create", "createEveryone"]},
    "graphMessage": {"type": "object"},
    "attachments": {"type": "array", "items": {"type": "object"}}
  }
}
```

### Nhánh createEveryone

1. Tạo case `createEveryone` trong **Switch**. Chọn **Microsoft Teams → Send a Microsoft Graph HTTP request**, đặt tên hành động `PostEveryone`. Dùng tài khoản công ty được phép gửi và tag cả nhóm trong chat. Tin được đăng bằng tài khoản kết nối Graph. Nếu công ty chặn quyền này, liên hệ quản trị viên Teams.
2. Chọn **POST**, Content-Type `application/json`. Trong **URI**, dùng biểu thức

```
concat('https://graph.microsoft.com/v1.0/chats/', uriComponent(variables('GroupId')), '/messages')
```

3. Trong **Body → Expression**, thay ký hiệu ID bằng đúng biến cố định ở trên

```
json(replace(string(triggerBody()?['graphMessage']), '<GROUP_ID>', variables('GroupId')))
```

4. Trong **Response** đồng bộ chọn HTTP 200 và đặt **Body → Expression** là `body('PostEveryone')`. App kiểm tra các trường `id`, `chatId` và `mentions` của tin thực tế. Nếu kết nối chỉ trả mã tin, đọc lại đúng tin đó bằng Graph rồi trả đối tượng tin đầy đủ. Không thêm bước đăng thẻ thứ hai.

Tham khảo [cấu trúc @Everyone của Microsoft](https://learn.microsoft.com/en-us/graph/api/chatmessage-get?view=graph-rest-1.0#example-5-get-a-chat-message-with-an-mention-for-everyone) và [gửi tin trong chat](https://learn.microsoft.com/en-us/graph/api/chatmessage-post?view=graph-rest-1.0). Đây là tin chat của tài khoản kết nối.

### Nhánh members

Nếu đã có flow HTTP nêu trên, bổ sung `members` vào schema và Switch ngay trên flow đó. Nhánh này chỉ đọc danh sách. Không đặt bước đăng thẻ bên ngoài Switch.

1. Thêm **Microsoft Teams → [List chat or channel members](https://learn.microsoft.com/en-us/connectors/teams/#list-chat-or-channel-members)**, đổi tên bước thành `ChatMembers`. Chọn **Group chat** và cố định nhóm trùng với bước PostCard. Không lấy ID nhóm từ dữ liệu người gọi gửi vào.
2. Thêm **Data Operations → Select**, đặt tên `MemberIds`. Trong **From**, dùng biểu thức `body('ChatMembers')?['value']`. Ở **Map**, tạo các dòng theo bảng. Có thể bỏ dòng email nếu chỉ dùng `{everyone}`. Trường `id` của bản ghi thành viên khác với `userId` của tài khoản.

| Khóa | Biểu thức |
|---|---|
| `userId` | `item()?['userId']` |
| `displayName` | `item()?['displayName']` |
| `email` | `item()?['email']` |

3. Thêm **Response** đồng bộ với HTTP 200 và Content-Type `application/json`. Dán biểu thức sau vào thẻ **Expression** của **Body**. Chỉ trả `complete` bằng true khi đã đọc hết danh sách. Bật phân trang nếu kết nối của bạn cần phân trang.

```
setProperty(setProperty(json('{"operation":"members","ok":true}'),'members',body('MemberIds')),'complete',empty(body('ChatMembers')?['@odata.nextLink']))
```

Ví dụ phản hồi với dữ liệu minh họa

```json
{
  "operation": "members",
  "ok": true,
  "complete": true,
  "members": [
    {"userId": "11111111-2222-4333-8444-555555555555", "displayName": "An", "email": "an@example.org"}
  ]
}
```

Khi thử riêng nhánh này, gửi `{"operation":"members"}` trong trình kiểm thử nội bộ của flow và kiểm tra kết quả. Lần gửi thật sử dụng cả hai trường sẽ gọi **createEveryone** sau khi app đối chiếu người phụ trách.

### Nhánh create

Dùng **Microsoft Teams → Post card in a chat or channel**. Chọn **Flow bot** và **Group chat**. Đặt tên bước là `PostCard`. Trong trường Adaptive Card, dùng biểu thức sau.

```
triggerBody()?['attachments']?[0]?['content']
```

Khi gửi thành công, trả HTTP 200 với nội dung `{"ok":true}`. Không cần trả mã tin nhắn để dùng **Update Message**.
