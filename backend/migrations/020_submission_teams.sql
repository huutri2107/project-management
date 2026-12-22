-- Existing single-team assignments remain in submissions.team_id.
CREATE TABLE submission_extra_teams (
    submission_id bigint NOT NULL REFERENCES submissions (submission_id) ON DELETE CASCADE,
    team_id bigint NOT NULL REFERENCES teams (team_id) ON DELETE CASCADE,
    PRIMARY KEY (submission_id, team_id)
);
ALTER TABLE submission_extra_teams ENABLE ROW LEVEL SECURITY;

-- A null owner inherits the submission's single team, including historical rows.
ALTER TABLE submission_items
    ADD COLUMN assigned_team_id bigint REFERENCES teams (team_id) ON DELETE SET NULL;
