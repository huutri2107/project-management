ALTER TABLE submissions
    ADD COLUMN additional_cost boolean NOT NULL DEFAULT FALSE,
    ADD COLUMN overtime boolean NOT NULL DEFAULT FALSE;
