import { Fragment } from 'react'
import type { SubmissionDetail } from '../api/submissions'
import { displaySubject } from '../subjectTypes'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { plural } from '../../../shared/lib/text'

interface Props {
  submission: SubmissionDetail
}

export function SubmissionDetails({ submission }: Props) {
  const { drawings, subject, status, additional_cost, extra_charge_id, overtime, overtime_hours, team_name } = submission
  const hasTeams = submission.team_ids.length > 1
  return (
    <>
      <section className="submission-subject" aria-label="Subject">
        <span>Subject</span>
        <strong>{displaySubject(subject) || '—'}</strong>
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
        {[submission.note, ...(submission.extra_notes ?? []).filter(value => value?.trim())].map((value, i) => value?.trim() && (
          <Fragment key={i}>
            <dt>{i ? 'Note ' + i : 'Note'}</dt>
            <dd className="submission-note-text">{value}</dd>
          </Fragment>
        ))}
      </dl>

      <div className={hasTeams ? 'sent-heading has-teams' : 'sent-heading'}>
        <h3>{plural(drawings.length, 'drawing')}</h3>
        {drawings.length > 0 && hasTeams && <span>Team</span>}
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
              <div className={hasTeams ? 'sent-row has-teams' : 'sent-row'}>
                <div>
                  <DrawingCode code={drawing.drawing_code} />
                  <small>{drawing.drawing_name}</small>
                </div>
                {hasTeams && (
                  <span className="sent-team">
                    {submission.team_names[submission.drawing_teams[drawing.drawing_id]!] ?? 'No team'}
                  </span>
                )}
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

