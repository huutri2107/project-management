import { useAsync } from '../../../shared/hooks/useAsync'
import type { Status } from '../../../shared/lib/codes'
import { listTeams, type Submission } from '../api/submissions'

export interface SubmissionFilterValues {
  dateFrom: string
  dateTo: string
  extraCharges: '' | 'yes' | 'no'
  overtime: '' | 'yes' | 'no'
  teamId: string
  status: Status | ''
}

export const EMPTY_SUBMISSION_FILTERS: SubmissionFilterValues = {
  dateFrom: '',
  dateTo: '',
  extraCharges: '',
  overtime: '',
  teamId: '',
  status: '',
}

export function filterSubmissions(
  submissions: Submission[],
  filters: SubmissionFilterValues,
): Submission[] {
  return submissions.filter((submission) =>
    (!filters.dateFrom || submission.submission_date >= filters.dateFrom) &&
    (!filters.dateTo || submission.submission_date <= filters.dateTo) &&
    (!filters.extraCharges || submission.additional_cost === (filters.extraCharges === 'yes')) &&
    (!filters.overtime || submission.overtime === (filters.overtime === 'yes')) &&
    (!filters.teamId || submission.team_ids.includes(Number(filters.teamId))) &&
    (!filters.status || submission.status === filters.status),
  )
}

interface Props {
  filters: SubmissionFilterValues
  onChange: (filters: SubmissionFilterValues) => void
  className?: string
}

export function SubmissionFilters({ filters, onChange, className }: Props) {
  const teams = useAsync((signal) => listTeams(signal), [])
  const update = (values: Partial<SubmissionFilterValues>) =>
    onChange({ ...filters, ...values })
  const active = Object.values(filters).some(Boolean)

  return (
    <div className={['submission-filters', className].filter(Boolean).join(' ')} aria-label="Filter submissions">
      <label className="submission-filter">
        <span>From</span>
        <input type="date" value={filters.dateFrom} max={filters.dateTo || undefined} onChange={(event) => update({ dateFrom: event.target.value })} />
      </label>
      <label className="submission-filter">
        <span>To</span>
        <input type="date" value={filters.dateTo} min={filters.dateFrom || undefined} onChange={(event) => update({ dateTo: event.target.value })} />
      </label>
      <label className="submission-filter">
        <span>Extra charges</span>
        <select value={filters.extraCharges} onChange={(event) => update({ extraCharges: event.target.value as SubmissionFilterValues['extraCharges'] })}>
          <option value="">All</option>
          <option value="yes">Yes</option>
          <option value="no">No</option>
        </select>
      </label>
      <label className="submission-filter">
        <span>Overtime</span>
        <select value={filters.overtime} onChange={(event) => update({ overtime: event.target.value as SubmissionFilterValues['overtime'] })}>
          <option value="">All</option>
          <option value="yes">Yes</option>
          <option value="no">No</option>
        </select>
      </label>
      <label className="submission-filter">
        <span>Team</span>
        <select value={filters.teamId} onChange={(event) => update({ teamId: event.target.value })}>
          <option value="">All teams</option>
          {(teams.data ?? []).map((team) => (
            <option key={team.team_id} value={team.team_id}>{team.team_name}</option>
          ))}
        </select>
      </label>
      <label className="submission-filter">
        <span>Status</span>
        <select value={filters.status} onChange={(event) => update({ status: event.target.value as Status | '' })}>
          <option value="">All</option>
          <option value="V">V</option>
          <option value="P">P</option>
          <option value="F">F</option>
        </select>
      </label>
      {active && (
        <button type="button" className="small" onClick={() => onChange(EMPTY_SUBMISSION_FILTERS)}>Clear filters</button>
      )}
    </div>
  )
}
