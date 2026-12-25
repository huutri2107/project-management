import { useState } from 'react'

import type { Project } from '../../projects'
import { createTeam } from '../api/submissions'
import type { CodeMeaning } from '../../../shared/lib/codes'
import { Dropdown } from '../../../shared/components/Dropdown'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import type { DrawingTeams } from './useDrawingTeams'
import { usePopover } from '../../../shared/hooks/usePopover'
import { Icon } from '../../../shared/components/Icon'
import {
  STATUS,
  type Channel,
  type Status,
} from '../../../shared/lib/codes'
import type { IndexMode } from '../api/submissions'
import { ChoiceGroup } from './ChoiceGroup'
import { SubjectField } from './SubjectField'

const INDEX_MODES: Record<IndexMode, CodeMeaning> = {
  numeric: { label: 'Numeric', note: '0 → 1 → 2 → 3' },
  alphabetic: { label: 'Alphabetic', note: '0 → a → b → c' },
}

type Notes = { note: string; extra_notes: (string | null)[] }

export function useSubmissionNotes(initial?: Notes) {
  const [note, setNote] = useState(initial?.note ?? '')
  const [extra, setExtra] = useState(initial?.extra_notes ?? [])
  const saved = initial?.extra_notes ?? []
  const extra_notes = extra.map(value => value?.trim() ? value : null)
  while (extra_notes.length > saved.length && extra_notes.at(-1) === null) extra_notes.pop()
  const changed = note !== (initial?.note ?? '') ||
    extra_notes.some((value, i) => value !== saved[i])
  return { note, setNote, extra, setExtra, changed, data: { note, extra_notes } }
}

export function SubmissionNote({ notes, disabled }: {
  notes: ReturnType<typeof useSubmissionNotes>
  disabled: boolean
}) {
  const { note, setNote, extra, setExtra } = notes
  function update(index: number, value: string | null) {
    setExtra(items => items.map((item, i) => i === index ? value : item))
  }
  return (
    <div className="submission-note">
      {[note, ...extra].flatMap((value, slot) => value === null ? [] : [{ value, slot }]).map(({ value, slot }, number) => {
        const label = number ? 'Note ' + number : 'Note'
        return (
          <div key={slot} className="field">
            <div className="note-toolbar">
              <span>{label}</span>
              {slot === 0 ? (
                <button type="button" className="small ghost" disabled={disabled}
                  onClick={() => setExtra(items => [...items, ''])}>
                  <Icon name="plus" /> Add note
                </button>
              ) : (
                <button type="button" className="small ghost" disabled={disabled}
                  aria-label={'Remove ' + label} title={'Remove ' + label} onClick={() => update(slot - 1, null)}>
                  <Icon name="trash" />
                </button>
              )}
            </div>
            <textarea aria-label={label} rows={3} autoFocus={slot > 0 && value === ''}
              placeholder="Add a note (optional)" value={value} disabled={disabled}
              onChange={event => slot ? update(slot - 1, event.target.value) : setNote(event.target.value)} />
          </div>
        )
      })}
    </div>
  )
}

export interface Fields {
  submission_date: string
  subject: string
  status: Status
  channel: Channel
  index_mode: IndexMode
  additional_cost: boolean
  extra_charge_id: string | null
  overtime: boolean
  overtime_hours: number | null
  team_ids: number[]
}

interface Props {
  teams: DrawingTeams['teams']
  projects: Project[]
  projectId: string
  fields: Fields
  showProject?: boolean
  showIndex: boolean
  disabled: boolean
  onProject: (projectId: string) => void
  onChange: (fields: Fields) => void
}

export const isValidDate = (date: string) => /^20\d\d-\d\d-\d\d$/.test(date)

/** Dự án, status và cách tăng index. Ngày lấy từ điểm được chọn trên timeline. */
export function SubmissionFields({
  teams,
  projects,
  projectId,
  fields,
  showProject = true,
  showIndex,
  disabled,
  onProject,
  onChange,
}: Props) {
  const picker = usePopover()
  const selectedNames = teams.data?.filter(team => fields.team_ids.includes(team.team_id))
    .map(team => team.team_name).join(' · ')
  const [addingTeam, setAddingTeam] = useState(false)
  const [teamName, setTeamName] = useState('')
  const [teamError, setTeamError] = useState<Error>()
  const [creatingTeam, setCreatingTeam] = useState(false)

  function toggleTeam(id: number, checked: boolean) {
    const ids = checked ? [...fields.team_ids, id] : fields.team_ids.filter(value => value !== id)
    onChange({ ...fields, team_ids: ids })
  }

  async function addTeam() {
    const name = teamName.trim()
    if (!name || creatingTeam) return
    setCreatingTeam(true)
    setTeamError(undefined)
    try {
      const team = await createTeam(name)
      toggleTeam(team.team_id, true)
      setTeamName('')
      setAddingTeam(false)
      teams.reload()
    } catch (error) {
      setTeamError(error as Error)
    } finally {
      setCreatingTeam(false)
    }
  }

  return (
    <fieldset className="form-fields" disabled={disabled || creatingTeam}>
      {showProject && (
        <Dropdown
          label="Project"
          placeholder="Choose a project…"
          options={projects.map((project) => ({
            value: project.project_id,
            label: project.project_id,
            note: project.project_name ?? undefined,
          }))}
          value={projectId}
          onChange={onProject}
        />
      )}

      <SubjectField value={fields.subject} onChange={subject => onChange({ ...fields, subject })} />

      <div className="field">
        <span>Assigned teams</span>
        <div className="team-control">
          <div className="menu team-picker" {...picker.rootProps}>
            <button
              type="button"
              aria-label={`Assigned teams: ${selectedNames || 'No team'}`}
              aria-expanded={picker.open}
              onClick={() => picker.setOpen(!picker.open)}
            >
              <span>{selectedNames || (fields.team_ids.length ? 'Loading teams…' : 'No team')}</span>
              <Icon name="down" />
            </button>
            {picker.open && (
              <div className="menu-panel" role="group" aria-label="Assigned teams">
                {(teams.data ?? []).map(({ team_id, team_name }) => (
                  <label className="menu-item" key={team_id}>
                    <input type="checkbox" checked={fields.team_ids.includes(team_id)}
                      onChange={event => toggleTeam(team_id, event.target.checked)} />
                    <span>{team_name}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
          <button type="button" className="small" onClick={() => setAddingTeam((open) => !open)}>
            {addingTeam ? 'Cancel' : '+ Add team'}
          </button>
        </div>
        {addingTeam && (
          <div className="team-add">
            <input
              value={teamName}
              maxLength={80}
              placeholder="Team name"
              onChange={(event) => setTeamName(event.target.value)}
            />
            <button type="button" className="small primary" disabled={!teamName.trim()} onClick={addTeam}>
              Add
            </button>
          </div>
        )}
        {teams.error && <ErrorMessage error={teams.error} onRetry={teams.reload} />}
        {teamError && <ErrorMessage error={teamError} />}
      </div>

      <ChoiceGroup
        label="Status"
        tone="status"
        displayCodeOnly
        options={STATUS}
        value={fields.status}
        onChange={(status) => onChange({ ...fields, status })}
      />
      {showIndex && (
        <ChoiceGroup
          label="Index"
          displayLabelOnly
          options={INDEX_MODES}
          value={fields.index_mode}
          onChange={(index_mode) => onChange({ ...fields, index_mode })}
        />
      )}
      <fieldset className="field">
        <legend>Additional costs</legend>
        <div className="choices choices-costs">
          <label>
            <input
              type="checkbox"
              checked={fields.additional_cost}
              onChange={(event) =>
                onChange({
                  ...fields,
                  additional_cost: event.target.checked,
                  extra_charge_id: event.target.checked ? fields.extra_charge_id : null,
                })
              }
            />
            <Icon name={fields.additional_cost ? 'check' : 'euro'} />
            <span>Extra charges</span>
          </label>
          <label>
            <input
              type="checkbox"
              checked={fields.overtime}
              onChange={(event) =>
                onChange({
                  ...fields,
                  overtime: event.target.checked,
                  overtime_hours: event.target.checked ? fields.overtime_hours : null,
                })
              }
            />
            <Icon name={fields.overtime ? 'check' : 'timer'} />
            <span>Overtime</span>
          </label>
        </div>
        {fields.additional_cost && (
          <label className="extra-charge-id">
            <span>Extra charges ID</span>
            <input
              type="text"
              maxLength={100}
              value={fields.extra_charge_id ?? ''}
              onChange={(event) =>
                onChange({ ...fields, extra_charge_id: event.target.value || null })
              }
              placeholder="Enter ID"
            />
          </label>
        )}
        {fields.overtime && (
          <label className="overtime-hours">
            <span>Overtime hours</span>
            <input
              type="number"
              min="0.25"
              step="0.25"
              value={fields.overtime_hours ?? ''}
              onChange={(event) =>
                onChange({
                  ...fields,
                  overtime_hours: event.target.value ? Number(event.target.value) : null,
                })
              }
              placeholder="Enter hours"
            />
          </label>
        )}
      </fieldset>
    </fieldset>
  )
}
