-- Existing timeline entries used submission_date as the first work day.
-- Convert multi-day entries so submission_date is the final work/submission day.
UPDATE submissions
SET submission_date = submission_date + duration_days - 1
WHERE duration_days > 1;
