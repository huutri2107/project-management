ALTER TABLE submissions
    ADD COLUMN extra_charge_id text
    CHECK (extra_charge_id IS NULL OR (length(btrim(extra_charge_id)) BETWEEN 1 AND 100));
