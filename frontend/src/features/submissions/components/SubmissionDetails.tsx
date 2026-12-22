import type { SubmissionDetail } from '../api/submissions'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { plural } from '../../../shared/lib/text'

interface Props {
  submission: SubmissionDetail
}

export function SubmissionDetails({ submission }: Props) {
  const { drawings, subject, status, additional_cost, extra_charge_id, overtime, overtime_hours, team_name } = submission
  return (
    <>
      <section className="submission-subject" aria-label="Subject">
        <span>Subject</span>
        <strong>{subject || '—'}</strong>
      </section>
      <dl className="properties">
        <dt>Status</dt>
        <dd>
          <StatusBadge status={status} />
        </dd>
        <dt>Additional Cost</dt>
        <dd>{additional_cost ? `Yes · ${extra_charge_id || '--'}` : 'No'}</dd>
        <dt>Overtime</dt>
        <dd>{overtime ? `Yes · ${overtime_hours ? `${overtime_hours} h` : '--'}` : 'No'}</dd>
        <dt>Assigned teams</dt>
        <dd className="assigned-teams">{team_name || 'No team'}</dd>
        {submission.note?.trim() && (
          <>
            <dt>Note</dt>
            <dd className="submission-note-text">{submission.note}</dd>
          </>
        )}
      </dl>

      <div className="sent-heading">
        <h3>{plural(drawings.length, 'drawing')}</h3>
        {drawings.length > 0 && <span>Index</span>}
      </div>
      {drawings.length === 0 ? (
        <p className="muted">No drawings are recorded for this submission.</p>
      ) : (
        <ul className="sent-list">
          {drawings.map((drawing, position) => (
            <li key={drawing.drawing_id}>
              {drawing.section !== drawings[position - 1]?.section && drawing.section && (
                <h4>{drawing.section}</h4>
              )}
              <div className="sent-row">
                <div>
                  <DrawingCode code={drawing.drawing_code} />
                  <small>{drawing.drawing_name}</small>
                  {submission.team_ids.length > 1 && (
                    <small className="assigned-teams">
                      {submission.team_names[submission.drawing_teams[drawing.drawing_id]!] ?? 'No team'}
                    </small>
                  )}
                </div>
                <span className="index">
                  <span className="sr-only">index </span>
                  {drawing.revision_index}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

