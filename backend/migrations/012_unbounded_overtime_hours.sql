ALTER TABLE submissions
    DROP CONSTRAINT submissions_overtime_hours_check,
    ALTER COLUMN overtime_hours TYPE numeric;

ALTER TABLE submissions
    ADD CONSTRAINT submissions_overtime_hours_positive
    CHECK (overtime_hours IS NULL OR overtime_hours > 0);
