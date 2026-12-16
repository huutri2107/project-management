-- Dòng tiêu đề nhóm trong sheet (cột A của file Planliste) là dòng riêng, sửa được như một ô Excel.
-- Bản vẽ và tiêu đề dùng chung dãy sort_order nên giữ được đúng thứ tự xen kẽ trong file.
CREATE TABLE drawing_sections (
    section_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id text NOT NULL REFERENCES projects (project_id) ON DELETE CASCADE,
    name       text NOT NULL CHECK (name ~ '^\S(.*\S)?$'),
    sort_order integer NOT NULL DEFAULT 0
);

CREATE INDEX drawing_sections_project_order_idx ON drawing_sections (project_id, sort_order, section_id);

-- Dự án đã nạp trước migration này: nạp tiêu đề một lần từ file Excel mẫu khi backend khởi động.
ALTER TABLE projects ADD COLUMN sections_seeded boolean NOT NULL DEFAULT false;

ALTER TABLE drawing_sections ENABLE ROW LEVEL SECURITY;
