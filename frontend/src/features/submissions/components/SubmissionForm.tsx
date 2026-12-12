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
import { isValidDate, SubmissionFields, type Fields } from './SubmissionFields'
import { useNextIndex } from './useNextIndex'
import { useSaveSubmission } from './useSaveSubmission'

interface Props {
  projects: Project[]
  /** Để nhắc khi ngày đã có lần gửi */
  submissions: Submission[]
  initialDate: string
  initialProjectId?: string
  onClose: () => void
  onCreated: (submission: SubmissionDetail) => void
  onUncertain: () => void
}

/** Tạo lần gửi: thông tin ở cột trái, chọn bản vẽ ở cột phải. */
export function SubmissionForm(props: Props) {
  const { projects, submissions, onClose } = props
  const [projectId, setProjectId] = useState(
    props.initialProjectId ?? (projects.length === 1 ? projects[0]!.project_id : ''),
  )
  // Mặc định giống file mẫu (task 04)
  const [fields, setFields] = useState<Fields>({
    submission_date: props.initialDate,
    status: 'V',
    format: 'S',
    channel: 'M',
  })
  const [selected, setSelected] = useState<Set<number>>(new Set())
  /** Bản vẽ đã chọn và được đánh dấu đã sửa. Mặc định không có: gửi lại thì giữ nguyên index */
  const [revised, setRevised] = useState<Set<number>>(new Set())

  const project = useAsync(
    async (signal) => (projectId ? getProject(projectId, signal) : undefined),
    [projectId],
  )
  // useAsync còn giữ dữ liệu cũ trong lúc tải dự án mới
  const detail = project.data?.project_id === projectId ? project.data : undefined
  const drawingIds = [...selected].sort((a, b) => a - b)
  const preview = useNextIndex(projectId, drawingIds)
  const { save, saving, error: saveError, clearError } = useSaveSubmission(props)

  const date = fields.submission_date
  const last = detail?.last_submission
  const sameDay = submissions.filter(
    (s) => s.project_id === projectId && s.submission_date === date,
  )
  const versandNr = preview.versandNr ?? (last?.versand_nr ?? 0) + 1
  const canSave = Boolean(detail) && isValidDate(date) && preview.ready && !saving

  function chooseProject(id: string) {
    setProjectId(id)
    setSelected(new Set())
    setRevised(new Set())
    clearError()
  }

  function select(next: Set<number>) {
    setSelected(next)
    // Bỏ chọn thì bỏ luôn dấu đã sửa, chọn lại không âm thầm tăng index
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
        drawing_ids: drawingIds,
        revised_ids: drawingIds.filter((id) => revised.has(id)),
      })
  }

  function close() {
    if (saving) return
    if (selected.size === 0 || window.confirm('Discard this submission?')) onClose()
  }

  function handleKeyDown(event: KeyboardEvent<Element>) {
    const target = event.target as Element
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      submit()
    } else if (event.key === '/' && !target.matches('input:not([type=checkbox], [type=radio])')) {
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
      title={detail ? `New submission #${versandNr}` : 'New submission'}
      subtitle={
        isValidDate(date)
          ? `${weekdayName(date)}, ${formatDate(date)}${detail ? ` · ${detail.project_id}` : ''}`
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
            ) : (
              <>
                <b>
                  {plural(selected.size, 'drawing')}, {revised.size || 'none'} revised.
                </b>{' '}
                A saved submission cannot be edited, so check before saving.
              </>
            )}
          </p>
          <button type="button" onClick={close} disabled={saving}>
            Cancel
          </button>
          <button type="button" className="primary" disabled={!canSave} onClick={submit}>
            {saving ? <span className="spinner" /> : <Icon name="check" />}
            {saving ? 'Saving…' : 'Save submission'}
            <kbd>Ctrl ↵</kbd>
          </button>
        </>
      }
    >
      <div className="compose">
        <div className="compose-column">
          <div className="compose-side">
            <SubmissionFields
              projects={projects}
              projectId={projectId}
              fields={fields}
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
            {isValidDate(date) && last && date < last.submission_date && (
              <div className="callout info">
                <Icon name="info" />
                <span>
                  This date is earlier than submission #{last.versand_nr} (
                  {formatDate(last.submission_date)}). Versand Nr and index still continue from it.
                </span>
              </div>
            )}

            {detail && (
              <SelectionSummary
                drawings={detail.drawings}
                selected={selected}
                revised={revised}
                nextIndex={preview.nextIndex}
                disabled={saving}
                onChange={select}
              />
            )}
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
