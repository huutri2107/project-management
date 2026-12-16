ALTER TABLE projects
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT now();
