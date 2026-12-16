import { useRef, useState } from 'react'

import { Icon } from '../../../shared/components/Icon'
import { usePopover } from '../../../shared/hooks/usePopover'
import {
  downloadBills,
  uploadCollectingHours,
  type BillFormat,
  type Submission,
} from '../api/submissions'

const billFormats: { format: BillFormat; label: string }[] = [
  { format: 'xls', label: 'Excel (.xls)' },
  { format: 'pdf', label: 'PDF' },
  { format: 'zip', label: 'Excel + PDF (.zip)' },
]

interface Props {
  submission: Submission
  onUploadComplete: () => void
}

export function CollectingHoursActions({ submission, onUploadComplete }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [exporting, setExporting] = useState(false)
  const { open, setOpen, close, rootProps } = usePopover()
  const [uploaded, setUploaded] = useState(false)
  const [error, setError] = useState('')
  const collected = submission.has_collecting_hours || uploaded
  const chargeId = submission.extra_charge_id?.trim().replace(/^Mehrkostenstelle\s*:\s*/i, '')
  const missingId = !chargeId || /^[. ]+$/.test(chargeId)
  const message = open && missingId ? 'ID Extra charges is required to export bills.' : error

  async function exportBills(format: BillFormat) {
    close()
    setExporting(true)
    setError('')
    try {
      await downloadBills(submission, format)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not export the bill.')
    } finally {
      setExporting(false)
    }
  }

  async function upload(file?: File) {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      await uploadCollectingHours(submission.submission_id, file)
      setUploaded(true)
      onUploadComplete()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not upload the Excel file.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  return (
    <div className="collecting-hours-actions" onClick={(event) => event.stopPropagation()}>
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
        className={`small collecting-hours-button${collected ? ' collected' : ''}`}
        disabled={busy || exporting}
        onClick={() => input.current?.click()}
      >
        {busy ? <span className="spinner" /> : collected && <Icon name="check" />}
        {collected ? 'Collected' : 'Collecting hours'}
      </button>
      <div className="menu picker bill-export" {...rootProps}>
        <button
          type="button"
          className={`small collecting-hours-button${collected ? ' primary' : ''}`}
          disabled={!collected || busy || exporting}
          aria-expanded={open && !missingId}
          aria-busy={exporting}
          title={collected ? undefined : 'Upload an Excel file using Collecting hours first'}
          onClick={() => {
            setError('')
            setOpen(!open)
          }}
        >
          {exporting ? <span className="spinner" /> : <Icon name="download" />}
          Export Bills
        </button>
        {open && !missingId && (
          <div className="menu-panel" role="group" aria-label="Bill format">
            {billFormats.map(({ format, label }) => (
              <button
                key={format}
                type="button"
                className="menu-item small"
                onClick={() => void exportBills(format)}
              >
                {label}
              </button>
            ))}
          </div>
        )}
      </div>
      {message && <span className="collecting-hours-error" role="alert">{message}</span>}
    </div>
  )
}
