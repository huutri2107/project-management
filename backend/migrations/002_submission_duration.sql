ALTER TABLE submissions
    ADD COLUMN duration_days integer NOT NULL DEFAULT 1
    CHECK (duration_days BETWEEN 1 AND 365);
