-- A deleted slot stays NULL so later notes keep their numbers.
ALTER TABLE submissions ADD COLUMN extra_notes text[] NOT NULL DEFAULT '{}';
