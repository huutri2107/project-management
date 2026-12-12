import { useEffect, useRef, useState, type FormEvent } from 'react'

import { deleteProject, type Project } from '../api/projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { plural } from '../../../shared/lib/text'

/** Chữ phải gõ ở bước 2 */
const CONFIRM_WORD = 'delete'

interface Props {
  project: Project
  onClose: () => void
  onDeleted: () => void
}

/** Xoá dự án phải xác nhận hai lần: đọc xem mất những gì, rồi gõ `delete`. */
export function DeleteProjectDialog({ project, onClose, onDeleted }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const [step, setStep] = useState<1 | 2>(1)
  const [typed, setTyped] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error>()

  useEffect(() => {
    const dialog = ref.current!
    if (!dialog.open) dialog.showModal()
    return () => dialog.close()
  }, [])

  async function remove(event: FormEvent) {
    event.preventDefault()
    if (typed !== CONFIRM_WORD) return
    setBusy(true)
    setError(undefined)
    try {
      await deleteProject(project.project_id)
      onDeleted()
    } catch (caught) {
      setError(caught as Error)
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={ref}
      className="delete-project"
      aria-labelledby="delete-project-title"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <form onSubmit={remove}>
        <p className="delete-step">Step {step} of 2</p>
        <h2 id="delete-project-title">
          {step === 1 ? 'Delete this project?' : 'Confirm deletion'}
        </h2>

        {step === 1 ? (
          <p>
            <b>{project.project_id}</b> and everything in it will be deleted:{' '}
            {plural(project.drawing_count, 'drawing')},{' '}
            {plural(project.submission_count, 'submission')} and the imported Excel file. This
            cannot be undone.
          </p>
        ) : (
          <label className="field">
            <span>
              Type <b>{CONFIRM_WORD}</b> to delete {project.project_id}
            </span>
            <input
              autoFocus
              value={typed}
              autoComplete="off"
              spellCheck={false}
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
        )}

        {error && <ErrorMessage error={error} />}

        <div className="actions">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          {step === 1 ? (
            <button key="next" type="button" className="danger" onClick={() => setStep(2)}>
              Continue
            </button>
          ) : (
            <button
              key="delete"
              type="submit"
              className="danger"
              disabled={busy || typed !== CONFIRM_WORD}
            >
              {busy ? <span className="spinner" /> : <Icon name="trash" />}
              Delete project
            </button>
          )}
        </div>
      </form>
    </dialog>
  )
}
