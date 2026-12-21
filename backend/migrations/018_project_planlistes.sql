-- Keep the uploaded workbook and its original row identities in the project's workspace.
CREATE TABLE project_planlistes (
    project_id text PRIMARY KEY REFERENCES projects(project_id) ON DELETE CASCADE,
    original bytea CHECK (octet_length(original) BETWEEN 1 AND 26214400),
    sources jsonb NOT NULL
);
ALTER TABLE project_planlistes ENABLE ROW LEVEL SECURITY;
