CREATE TABLE teams (
    team_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    team_name text NOT NULL UNIQUE CHECK (team_name ~ '^\S(.*\S)?$')
);

INSERT INTO teams (team_name) VALUES ('Team 1'), ('Team 2')
ON CONFLICT (team_name) DO NOTHING;

ALTER TABLE submissions
    ADD COLUMN team_id bigint REFERENCES teams (team_id) ON DELETE SET NULL;

CREATE INDEX submissions_team_idx ON submissions (team_id);

