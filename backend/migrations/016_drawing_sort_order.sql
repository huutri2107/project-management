-- Thứ tự bản vẽ trong sheet, tách khỏi drawing_id (bản vẽ nạp từ file giữ nguyên thứ tự cũ).
ALTER TABLE drawings ADD COLUMN sort_order integer NOT NULL DEFAULT 0;

WITH ordered AS (
    SELECT drawing_id,
           row_number() OVER (PARTITION BY project_id ORDER BY drawing_id) AS position
    FROM drawings
)
UPDATE drawings d
SET sort_order = ordered.position
FROM ordered
WHERE d.drawing_id = ordered.drawing_id;

CREATE INDEX drawings_project_order_idx ON drawings (project_id, sort_order, drawing_id);
