import { useRef, useState } from 'react'

import { Icon } from '../../../shared/components/Icon'
import {
  uploadCollectingHours,
  type Submission,
} from '../api/submissions'

interface Props {
  submission: Submission
  onUploadComplete: () => void
}

export function CollectingHoursActions({ submission, onUploadComplete }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function upload(file?: File) {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      await uploadCollectingHours(submission.submission_id, file)
      onUploadComplete()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not upload the Excel file.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  return (
    <span className="collecting-hours-actions" onClick={(event) => event.stopPropagation()}>
      <input
        ref={input}
        className="sr-only"
        type="file"
        accept=".xlsx,.xlsm,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel.sheet.macroEnabled.12"
        onChange={(event) => void upload(event.currentTarget.files?.[0])}
        aria-label={`Choose collecting hours Excel for submission ${submission.versand_nr}`}
      />
      <button
        type="button"
        className="small collecting-hours-button"
        disabled={busy}
        onClick={() => input.current?.click()}
      >
        {busy ? <span className="spinner" /> : submission.has_collecting_hours && <Icon name="check" />}
        Collecting hours
      </button>
      <button
        type="button"
        className="small collecting-hours-button"
        disabled
        title="Available when the Bills template is provided"
      >
        <Icon name="download" />
        Export Bills
      </button>
      {error && <span className="collecting-hours-error" role="status">{error}</span>}
    </span>
  )
}
