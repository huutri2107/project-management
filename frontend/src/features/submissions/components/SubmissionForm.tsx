import { useState, type KeyboardEvent } from 'react'

import { getProject, type Project } from '../../projects'
import type { Submission, SubmissionDetail } from '../api/submissions'
import { useAsync } from '../../../shared/hooks/useAsync'
import { formatDate, weekdayName } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import { Drawer } from '../../../shared/components/Drawer'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { ResizeHandle } from '../../../shared/components/ResizeHandle'
import { Skeleton } from '../../../shared/components/Loading'
import { DrawingPicker } from './DrawingPicker'
import { ProjectChooser } from './ProjectChooser'
import { SelectionSummary } from './SelectionSummary'
import { useDrawingTeams } from './useDrawingTeams'
import { isValidDate, SubmissionFields, SubmissionNote, useSubmissionNotes, type Fields } from './SubmissionFields'
import { useNextIndex } from './useNextIndex'
import { useSaveSubmission } from './useSaveSubmission'
import { DEFAULT_SUBJECT } from '../subjectTypes'

interface Props {
  projects: Project[]
  /** Äá»ƒ nháº¯c khi ngÃ y Ä‘Ã£ cÃ³ láº§n gá»­i */
  submissions: Submission[]
  initialDate: string
  initialProjectId?: string
  onClose: () => void
  onCreated: (submission: SubmissionDetail) => void
  onUncertain: () => void
}

/** Táº¡o láº§n gá»­i: thÃ´ng tin á»Ÿ cá»™t trÃ¡i, chá»n báº£n váº½ á»Ÿ cá»™t pháº£i. */
export function SubmissionForm(props: Props) {
  const { projects, submissions, onClose } = props
  const [projectId, setProjectId] = useState(
    props.initialProjectId ?? (projects.length === 1 ? projects[0]!.project_id : ''),
  )
  // Máº·c Ä‘á»‹nh giá»‘ng file máº«u (task 04)
  const [fields, setFields] = useState<Fields>({
    submission_date: props.initialDate,
    subject: DEFAULT_SUBJECT,
    status: 'V',
    channel: 'M',
    index_mode: 'alphabetic',
    additional_cost: false,
    extra_charge_id: null,
    overtime: false,
    overtime_hours: null,
    team_ids: [],
  })
  const notes = useSubmissionNotes()
  const [selected, setSelected] = useState<Set<number>>(new Set())
  /** Báº£n váº½ Ä‘Ã£ chá»n vÃ  Ä‘Æ°á»£c Ä‘Ã¡nh dáº¥u Ä‘Ã£ sá»­a. Máº·c Ä‘á»‹nh khÃ´ng cÃ³: gá»­i láº¡i thÃ¬ giá»¯ nguyÃªn index */
  const [revised, setRevised] = useState<Set<number>>(new Set())

  const project = useAsync(
    async (signal) => (projectId ? getProject(projectId, signal) : undefined),
    [projectId],
  )
  // useAsync cÃ²n giá»¯ dá»¯ liá»‡u cÅ© trong lÃºc táº£i dá»± Ã¡n má»›i
  const detail = project.data?.project_id === projectId ? project.data : undefined
  const drawingIds = [...selected].sort((a, b) => a - b)
  const assignments = useDrawingTeams(fields.team_ids, selected)
  const preview = useNextIndex(projectId, drawingIds, fields.index_mode, fields.submission_date)
  const { save, saving, error: saveError, clearError } = useSaveSubmission(props)

  const date = fields.submission_date
  const last = detail?.last_submission
  const sameDay = submissions.filter(
    (s) => s.project_id === projectId && s.submission_date === date,
  )
  const exhaustedIndexes = detail?.drawings
    .filter(
      (drawing) => revised.has(drawing.drawing_id) && preview.nextIndex.get(drawing.drawing_id) == null,
    )
    .map((drawing) => drawing.drawing_code) ?? []
  const versandNr =
    preview.versandNr ??
    submissions.filter((submission) =>
      submission.project_id === projectId && submission.submission_date <= date,
    ).length +
      1
  const canSave = !assignments.missing &&
    Boolean(detail) && isValidDate(date) && preview.ready && exhaustedIndexes.length === 0 &&
    (!fields.overtime || fields.overtime_hours === null || fields.overtime_hours > 0) && !saving

  function chooseProject(id: string) {
    setProjectId(id)
    setSelected(new Set())
    setRevised(new Set())
    clearError()
  }

  function select(next: Set<number>) {
    setSelected(next)
    // Bá» chá»n thÃ¬ bá» luÃ´n dáº¥u Ä‘Ã£ sá»­a, chá»n láº¡i khÃ´ng Ã¢m tháº§m tÄƒng index
    setRevised(new Set([...revised].filter((id) => next.has(id))))
    clearError()
  }

  function revise(ids: number[], value: boolean) {
    const next = new Set(revised)
    for (const id of ids) {
      if (value) next.add(id)
      else next.delete(id)
    }
    setRevised(next)
    clearError()
  }

  function submit() {
    if (detail && canSave) save(detail, {
        ...fields,
        subject: fields.subject.trimEnd(),
        drawing_teams: assignments.data,
        ...notes.data,
        format: 'S',
        drawing_ids: drawingIds,
        revised_ids: drawingIds.filter((id) => revised.has(id)),
      })
  }

  function close() {
    if (saving) return
    if ((!selected.size && !notes.changed) || window.confirm('Discard this submission?')) onClose()
  }

  function handleKeyDown(event: KeyboardEvent<Element>) {
    const target = event.target as Element
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      submit()
    } else if (event.key === '/' && !target.matches('textarea, input:not([type=checkbox], [type=radio])')) {
      event.preventDefault()
      event.currentTarget.querySelector<HTMLInputElement>('input[type=search]')?.focus()
    }
  }

  return (
    <Drawer
      wide
      closeOnBackdrop={false}
      onClose={close}
      onKeyDown={handleKeyDown}
      title={detail ? `Submission #${versandNr}` : 'Submission'}
      centerLabel={
        detail && `${detail.project_id}${detail.project_name ? ` · ${detail.project_name}` : ''}`
      }
      subtitle={
        isValidDate(date)
          ? `${weekdayName(date)}, ${formatDate(date)}`
          : 'No date yet'
      }
      footer={
        <>
          {saveError && <ErrorMessage error={saveError} />}
          <p className="form-hint" role="status">
            {!projectId ? (
              'Choose a project to continue.'
            ) : selected.size === 0 ? (
              'Select at least one drawing.'
            ) : assignments.missing ? (
              'Choose a team for each selected drawing.'
            ) : (
              <>
                <b>
                  {plural(selected.size, 'drawing')}, {revised.size || 'no'} index increases.
                </b>{' '}
                You can edit or delete this submission later.
              </>
            )}
          </p>
          <button type="button" onClick={close} disabled={saving}>
            Cancel
          </button>
          <button type="button" className="primary" disabled={!canSave} onClick={submit}>
            {saving && <span className="spinner" />}
            {saving ? 'Saving…' : 'Save submission'}
          </button>
        </>
      }
    >
      <div className="compose">
        <div className="compose-column">
          <div className="compose-side">
            <SubmissionFields
              teams={assignments.teams}
              projects={projects}
              projectId={projectId}
              fields={fields}
              showProject={false}
              showIndex={revised.size > 0}
              disabled={saving}
              onProject={chooseProject}
              onChange={setFields}
            />

            {sameDay.length > 0 && (
              <div className="callout warning">
                <Icon name="alert" />
                <span>
                  This project already has {sameDay.map((s) => `#${s.versand_nr}`).join(', ')} on{' '}
                  {formatDate(date)}.
                </span>
              </div>
            )}
            {preview.ready && exhaustedIndexes.length > 0 && (
              <div className="callout warning">
                <Icon name="alert" />
                <span>
                  No next index in this sequence for {exhaustedIndexes.join(', ')}. Choose Numeric or
                  clear the Increase checkbox.
                </span>
              </div>
            )}
            {isValidDate(date) && last && date < last.submission_date && (
              <div className="callout info">
                <Icon name="info" />
                <span>
                  This submission will be inserted before #{last.versand_nr} by date; later
                  submissions will be renumbered automatically.
                </span>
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
          {!projectId && (
            <ProjectChooser projects={projects} onChoose={chooseProject} />
          )}
          {projectId && !detail && !project.error && (
            <Skeleton label="Loading drawings…" rows={12} />
          )}
          {detail && (
            <DrawingPicker
              assignments={assignments}
              key={detail.project_id}
              drawings={detail.drawings}
              selected={selected}
              revised={revised}
              nextIndex={preview.nextIndex}
              disabled={saving}
              onChange={select}
              onRevise={revise}
            />
          )}
        </div>
      </div>
    </Drawer>
  )
}
