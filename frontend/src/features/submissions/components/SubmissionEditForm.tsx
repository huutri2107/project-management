import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'

import { getProject, type Project } from '../../projects'
import type { SubmissionDetail, SubmissionUpdate } from '../api/submissions'
import { useAsync } from '../../../shared/hooks/useAsync'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { ResizeHandle } from '../../../shared/components/ResizeHandle'
import { Skeleton } from '../../../shared/components/Loading'
import { plural } from '../../../shared/lib/text'
import { DrawingPicker } from './DrawingPicker'
import { SelectionSummary } from './SelectionSummary'
import { useDrawingTeams } from './useDrawingTeams'
import { isValidDate, SubmissionFields, SubmissionNote, useSubmissionNotes, type Fields } from './SubmissionFields'
import { useNextIndex } from './useNextIndex'

interface Props {
  projects: Project[]
  submission: SubmissionDetail
  onSavingChange: (saving: boolean) => void
  onCanSaveChange: (canSave: boolean) => void
  onSave: (data: SubmissionUpdate) => Promise<void>
}

export function SubmissionEditForm({
  projects,
  submission,
  onSavingChange,
  onCanSaveChange,
  onSave,
}: Props) {
  const projectId = submission.project_id
  const notes = useSubmissionNotes(submission)
  const [otherEdits, setOtherEdits] = useState(false)
  const [fields, setFields] = useState<Fields>({
    submission_date: submission.submission_date,
    subject: submission.subject,
    status: submission.status,
    channel: submission.channel,
    index_mode: 'alphabetic',
    additional_cost: submission.additional_cost,
    extra_charge_id: submission.extra_charge_id,
    overtime: submission.overtime,
    overtime_hours: submission.overtime_hours,
    team_ids: submission.team_ids,
  })
  const [selected, setSelected] = useState(
    () => new Set(submission.drawings.map((drawing) => drawing.drawing_id)),
  )
  const [revised, setRevised] = useState<Set<number>>(new Set())
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<Error>()
  const initialized = useRef(false)

  const project = useAsync(
    (signal) => getProject(projectId, signal, submission.submission_id),
    [projectId, submission.submission_id],
  )
  const detail = project.data?.project_id === projectId ? project.data : undefined
  const drawingIds = [...selected].sort((a, b) => a - b)
  const assignments = useDrawingTeams(fields.team_ids, selected, submission.drawing_teams)
  const teamsChanged = fields.team_ids !== submission.team_ids || assignments.changed
  const metadataOnly = !otherEdits && (teamsChanged || notes.changed)
  const preview = useNextIndex(
    projectId,
    drawingIds,
    fields.index_mode,
    fields.submission_date,
    submission.submission_id,
  )

  useEffect(() => {
    if (!detail || initialized.current) return
    const stored = new Map(submission.drawings.map((drawing) => [drawing.drawing_id, drawing.revision_index]))
    const changed = detail.drawings.filter((drawing) => {
      const value = stored.get(drawing.drawing_id)
      return selected.has(drawing.drawing_id) && value !== undefined && value !== (drawing.current_index ?? '0')
    })
    setRevised(new Set(changed.map((drawing) => drawing.drawing_id)))
    const sample = changed[0] && stored.get(changed[0].drawing_id)
    if (sample && /^\d+$/.test(sample)) {
      setFields((current) => ({ ...current, index_mode: 'numeric' }))
    }
    initialized.current = true
  }, [detail, selected, submission.drawings])

  const exhausted = detail?.drawings
    .filter((drawing) => revised.has(drawing.drawing_id) && preview.nextIndex.get(drawing.drawing_id) == null)
    .map((drawing) => drawing.drawing_code) ?? []
  const canSave = !saving && !assignments.missing && (metadataOnly || (
    Boolean(detail) &&
    drawingIds.length > 0 &&
    isValidDate(fields.submission_date) &&
    preview.ready &&
    exhausted.length === 0 &&
    (!fields.overtime || fields.overtime_hours === null || fields.overtime_hours > 0)
  ))

  useEffect(() => onCanSaveChange(canSave), [canSave, onCanSaveChange])

  function select(next: Set<number>) {
    setOtherEdits(true)
    setSelected(next)
    setRevised((current) => new Set([...current].filter((id) => next.has(id))))
    setError(undefined)
  }

  function revise(ids: number[], value: boolean) {
    setOtherEdits(true)
    setRevised((current) => {
      const next = new Set(current)
      for (const id of ids) {
        if (value) next.add(id)
        else next.delete(id)
      }
      return next
    })
    setError(undefined)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!canSave) return
    setSaving(true)
    onSavingChange(true)
    setError(undefined)
    try {
      const teams = { team_ids: fields.team_ids, drawing_teams: assignments.data }
      await onSave(metadataOnly ? (teamsChanged ? { ...notes.data, ...teams } : notes.data) : {
        submission_date: fields.submission_date,
        subject: fields.subject.trimEnd(),
        ...notes.data,
        status: fields.status,
        additional_cost: fields.additional_cost,
        extra_charge_id: fields.extra_charge_id,
        overtime: fields.overtime,
        overtime_hours: fields.overtime_hours,
        ...teams,
        index_mode: fields.index_mode,
        drawing_ids: drawingIds,
        revised_ids: drawingIds.filter((id) => revised.has(id)),
      })
    } catch (caught) {
      setError(caught as Error)
    } finally {
      setSaving(false)
      onSavingChange(false)
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLFormElement>) {
    const target = event.target as Element
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      event.currentTarget.requestSubmit()
    } else if (event.key === '/' && !target.matches('textarea, input:not([type=checkbox], [type=radio])')) {
      event.preventDefault()
      event.currentTarget.querySelector<HTMLInputElement>('input[type=search]')?.focus()
    }
  }

  return (
    <form id="submission-edit-form" className="compose" onSubmit={submit} onKeyDown={handleKeyDown}>
      <div className="compose-column">
        <div className="compose-side">
          <SubmissionFields
            teams={assignments.teams}
            projects={projects.filter((project) => project.project_id === projectId)}
            projectId={projectId}
            fields={fields}
            showProject={false}
            showIndex={revised.size > 0}
            disabled={saving}
            onProject={() => {}}
            onChange={(next) => {
              if (next.team_ids === fields.team_ids) setOtherEdits(true)
              setFields(next)
            }}
          />
          {preview.ready && exhausted.length > 0 && (
            <div className="callout warning">
              <span>No next index for {exhausted.join(', ')}. Choose Numeric or clear Increase.</span>
            </div>
          )}
          {detail && (
            <SelectionSummary
              assignments={assignments}
              drawings={detail.drawings}
              selected={selected}
              revised={revised}
              nextIndex={preview.nextIndex}
              disabled={saving}
              onChange={select}
            />
          )}
          <SubmissionNote notes={notes} disabled={saving} />
          {error && <ErrorMessage error={error} />}
        </div>
        <ResizeHandle
          label="Resize settings column"
          variable="--compose-side-width"
          edge="right"
          min={260}
          max={520}
        />
      </div>
      <div className="compose-main">
        {preview.error && <ErrorMessage error={preview.error} onRetry={preview.retry} />}
        {project.error && <ErrorMessage error={project.error} onRetry={project.reload} />}
        {!detail && !project.error && <Skeleton label="Loading drawings…" rows={12} />}
        {detail && (
          <DrawingPicker
            assignments={assignments}
            key={`${detail.project_id}-${submission.submission_id}`}
            drawings={detail.drawings}
            selected={selected}
            revised={revised}
            nextIndex={preview.nextIndex}
            disabled={saving}
            onChange={select}
            onRevise={revise}
          />
        )}
        {detail && drawingIds.length > 0 && (
          <p className="form-hint">
            {plural(drawingIds.length, 'drawing')}, {revised.size || 'no'} index increases.
          </p>
        )}
      </div>
    </form>
  )
}
