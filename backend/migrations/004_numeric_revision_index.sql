ALTER TABLE submission_items
    DROP CONSTRAINT submission_items_revision_index_check;

ALTER TABLE submission_items
    ADD CONSTRAINT submission_items_revision_index_check
    CHECK (revision_index ~ '^(0|[1-9][0-9]*|[a-z]+)$');
