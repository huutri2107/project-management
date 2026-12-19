-- Schema tối thiểu (docs/tasks/02-database-schema.md): database không lưu toạ độ hay cách trình bày của file Excel.
-- Một lần gửi (submissions) gồm nhiều bản vẽ (submission_items), mỗi bản vẽ có index riêng.

-- The migration runner sets the workspace search_path before applying this file.

CREATE TABLE projects (
    project_id   text PRIMARY KEY CHECK (project_id ~ '^\S(.*\S)?$'),
    project_name text,
    start_date   date,
    recipient    text
);

CREATE TABLE drawings (
    drawing_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,  -- tăng theo thứ tự nạp
    project_id   text NOT NULL REFERENCES projects (project_id),
    drawing_code text NOT NULL CHECK (drawing_code ~ '^\S(.*\S)?$'),
    drawing_name text,
    section      text,
    UNIQUE (project_id, drawing_code)
);

CREATE TABLE submissions (
    submission_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id      text NOT NULL REFERENCES projects (project_id),
    versand_nr      integer NOT NULL CHECK (versand_nr > 0),
    submission_date date NOT NULL,
    status          text NOT NULL CHECK (status IN ('V', 'P', 'F')),
    format          text NOT NULL CHECK (format IN ('H', 'S')),
    channel         text NOT NULL CHECK (channel IN ('P', 'M', 'W')),
    UNIQUE (project_id, versand_nr)
);

-- Timeline: lọc theo dự án, và timeline chung cho mọi dự án
CREATE INDEX submissions_project_date_idx ON submissions (project_id, submission_date);
CREATE INDEX submissions_date_idx ON submissions (submission_date);

-- Bản vẽ và lần gửi phải cùng một dự án: backend kiểm tra khi ghi, database không ràng buộc
CREATE TABLE submission_items (
    -- Xoá lần gửi thì xoá luôn các dòng của nó
    submission_id  bigint NOT NULL REFERENCES submissions (submission_id) ON DELETE CASCADE,
    -- Bản vẽ đã gửi thì không xoá được
    drawing_id     bigint NOT NULL REFERENCES drawings (drawing_id),
    revision_index text NOT NULL CHECK (revision_index ~ '^(0|[a-z]+)$'),  -- 0, a, b, c...
    PRIMARY KEY (submission_id, drawing_id)
);

-- Tìm index gần nhất của một bản vẽ
CREATE INDEX submission_items_drawing_idx ON submission_items (drawing_id);

-- Supabase mở schema public qua Data API cho anon/authenticated. Bật RLS và không tạo
-- policy nào: chỉ backend (chủ sở hữu bảng) đọc/ghi được.
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE drawings ENABLE ROW LEVEL SECURITY;
ALTER TABLE submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE submission_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY;
