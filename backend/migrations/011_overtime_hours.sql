ALTER TABLE submissions
    ADD COLUMN overtime_hours numeric(5, 2)
    CHECK (overtime_hours IS NULL OR (overtime_hours > 0 AND overtime_hours <= 24));
