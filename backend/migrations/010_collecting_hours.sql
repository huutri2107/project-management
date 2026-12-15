CREATE TABLE collecting_hours_files (
    submission_id bigint PRIMARY KEY REFERENCES submissions (submission_id) ON DELETE CASCADE,
    file_extension text NOT NULL CHECK (file_extension IN ('xlsx', 'xlsm')),
    original_name text NOT NULL,
    uploaded_at timestamptz NOT NULL DEFAULT now()
);
