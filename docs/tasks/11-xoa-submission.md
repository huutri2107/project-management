# 11 — Xoá lần gửi và bản vẽ trong lần gửi

**Phụ thuộc:** 04, 05 · **Trạng thái:** xong

- Chỉ xoá được **lần gửi mới nhất của dự án**. Nhờ vậy Versand Nr không bị lủng và index, status của bản vẽ
  quay về như trước lần đó. Lần gửi bị xoá thì số của nó được dùng lại.
- Gỡ được từng bản vẽ khỏi lần gửi mới nhất; gỡ bản vẽ cuối cùng thì xoá luôn lần gửi.
- Luôn hỏi lại trước khi xoá; không hoàn tác được.

API: `DELETE /api/submissions/{id}`, `DELETE /api/submissions/{id}/items/{drawing_id}`; `409` nếu không phải lần
mới nhất.

Sửa lần gửi vẫn để sau.
