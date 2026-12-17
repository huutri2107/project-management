import { useRef, useState, type FormEvent } from 'react'

import { ApiError } from '../../../shared/api/client'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { setEstimatedCount, type Project } from '../api/projects'

function difference(actual: number, estimate: number) {
  const change = actual - estimate
  const signed = change > 0 ? `+${change}` : String(change)
  if (!estimate) return signed
  const percent = (change / estimate).toLocaleString('en', {
    style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero',
  })
  return `${signed} (${percent})`
}

interface Props {
  project: Project
  onChanged: () => void
}

export function EstimatedPlanliste({ project, onChanged }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [input, setInput] = useState('')
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error>()
  const [saved, setSaved] = useState<number>()
  const fixed = project.estimated_drawing_count ?? saved
  const valid = /^\d+$/.test(input.trim()) && Number(input) <= 2147483647
  const estimate = fixed ?? (valid ? Number(input) : undefined)
  const actual = project.drawing_count

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || fixed !== undefined || estimate === undefined) return
    if (!review) {
      setReview(true)
      return
    }
    setBusy(true)
    setError(undefined)
    try {
      const result = await setEstimatedCount(project.project_id, estimate)
      setSaved(result.drawing_count)
      dialog.current?.close()
      onChanged()
    } catch (caught) {
      setError(caught as Error)
      if (caught instanceof ApiError && caught.status === 409) onChanged()
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button
        type="button"
        className="estimate-button"
        onClick={() => {
          setInput('')
          setReview(false)
          setError(undefined)
          dialog.current?.showModal()
        }}
      >
        <span><Icon name={fixed === undefined ? 'pencil' : 'approved'} /> Estimated drawing quantity</span>
        {fixed !== undefined && (
          <small>{fixed} estimated · {difference(actual, fixed)}</small>
        )}
      </button>
      <dialog
        ref={dialog}
        className="estimate-dialog"
        aria-label="Estimated Planliste"
        onCancel={(event) => { if (busy) event.preventDefault() }}
      >
        <form onSubmit={submit}>
          <header>
            <h2>Estimated Planliste</h2>
            <p>{project.project_id}</p>
          </header>
          {fixed !== undefined ? (
            <p>This estimate is fixed. The current count follows Edit Planliste.</p>
          ) : review ? (
            <p>Save <b>{estimate} drawings</b> as the original estimate? You cannot change this number after saving.</p>
          ) : (
            <label className="field">
              <span>Estimated drawing count from the original Excel file</span>
              <input
                autoFocus
                type="text"
                inputMode="numeric"
                autoComplete="off"
                placeholder="Enter or paste a whole number"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                aria-invalid={!!input && !valid}
              />
              {!!input && !valid && <small role="alert">Enter a whole number from 0 to 2,147,483,647.</small>}
            </label>
          )}
          {error && <ErrorMessage error={error} />}
          <div className="actions">
            <button type="button" disabled={busy} onClick={() => dialog.current?.close()}>
              {fixed === undefined ? 'Cancel' : 'Close'}
            </button>
            {fixed === undefined && (
              <>
                {review && (
                  <button type="button" disabled={busy} onClick={() => setReview(false)}>Back</button>
                )}
                <button type="submit" className="primary" disabled={busy || !valid}>
                  {busy && <span className="spinner" />}
                  {review ? 'Save and lock' : 'Review estimate'}
                </button>
              </>
            )}
          </div>
        </form>
      </dialog>
    </>
  )
}
