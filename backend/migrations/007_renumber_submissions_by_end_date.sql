WITH offset_value AS (
    SELECT coalesce(max(versand_nr), 0) + count(*) + 1 AS value
    FROM submissions
)
UPDATE submissions
SET versand_nr = submissions.versand_nr + offset_value.value
FROM offset_value;

WITH ranked AS (
    SELECT submission_id,
           row_number() OVER (
               PARTITION BY project_id
               ORDER BY submission_date, submission_id
           ) AS nr
    FROM submissions
)
UPDATE submissions s
SET versand_nr = ranked.nr
FROM ranked
WHERE ranked.submission_id = s.submission_id;
