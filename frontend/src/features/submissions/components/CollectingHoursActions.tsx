import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

import { Drawer } from '../../../shared/components/Drawer'
import { Icon } from '../../../shared/components/Icon'
import { usePopover } from '../../../shared/hooks/usePopover'
import {
  downloadBills,
  getBillScope,
  getHoursLink,
  syncHoursLink,
  unlinkHours,
  uploadCollectingHours,
  type BillFormat,
  type BillScope,
  type HoursLink,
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
  const [editing, setEditing] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [scope, setScope] = useState<BillScope | null>(null)
  const { open, setOpen, close, rootProps } = usePopover()
  const [uploaded, setUploaded] = useState(false)
  const [error, setError] = useState('')
  const collected = submission.has_collecting_hours || uploaded
  const chargeId = submission.extra_charge_id?.trim().replace(/^Mehrkostenstelle\s*:\s*/i, '')
  const missingId = !chargeId || /^[. ]+$/.test(chargeId)
  const message = open && missingId ? 'ID Extra charges is required to export bills.' : error

  async function chooseBills() {
    setError('')
    if (open || missingId) {
      setOpen(!open)
      return
    }
    setExporting(true)
    try {
      const options = await getBillScope(submission.submission_id)
      if (options) setScope(options)
      else setOpen(true)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not read the hours file.')
    } finally {
      setExporting(false)
    }
  }

  async function exportBills(format: BillFormat, numbers?: number[]) {
    setScope(null)
    close()
    setExporting(true)
    setError('')
    try {
      await downloadBills(submission, format, numbers)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not export the bill.')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="collecting-hours-actions" onClick={(event) => event.stopPropagation()}>
      {editing && createPortal(
        <HoursSource submission={submission} onClose={() => setEditing(false)} onUploadComplete={() => {
          setUploaded(true)
          setEditing(false)
          onUploadComplete()
        }} />,
        document.body,
      )}
      <button
        type="button"
        className={`small collecting-hours-button${collected ? ' collected' : ''}`}
        disabled={exporting}
        aria-haspopup="dialog"
        title="Link OneDrive or upload Excel"
        onClick={() => { close(); setError(''); setEditing(true) }}
      >
        {collected && <Icon name="check" />}
        {collected ? 'Collected' : 'Collecting hours'}
      </button>
      <div className="menu picker bill-export" {...rootProps}>
        <button
          type="button"
          className={`small collecting-hours-button${collected ? ' primary' : ''}`}
          disabled={!collected || exporting}
          aria-expanded={!!scope || (open && !missingId)}
          aria-busy={exporting}
          title={collected ? undefined : 'Link OneDrive or upload Excel in Collecting hours first'}
          onClick={() => void chooseBills()}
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
      {scope && createPortal(
        <BillSelection scope={scope} submission={submission} onClose={() => setScope(null)} onExport={exportBills} />,
        document.body,
      )}
      {message && <span className="collecting-hours-error" role="alert">{message}</span>}
    </div>
  )
}

function HoursSource({ submission, onClose, onUploadComplete }: Props & { onClose: () => void }) {
  const id = submission.submission_id
  const input = useRef<HTMLInputElement>(null)
  const [link, setLink] = useState<HoursLink | null>(null)
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    getHoursLink(id, signal).then((saved) => {
      if (signal.aborted) return
      setLink(saved)
      setUrl(saved?.url ?? '')
    }).catch(() => {
      if (!signal.aborted) setError('Could not load the saved link. Reopen Collecting hours to retry.')
    }).finally(() => {
      if (!signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [id])

  async function save(action: () => Promise<unknown>) {
    if (loading || busy) return
    setBusy(true)
    setError('')
    try {
      await action()
      onUploadComplete()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not update collecting hours.')
      setBusy(false)
    }
  }

  return (
    <Drawer
      eyebrow={submission.project_id}
      title="Collecting hours"
      subtitle={`Submission #${submission.versand_nr} · ${submission.extra_charge_id || 'No ID Extra charges'}`}
      onClose={() => { if (!busy) onClose() }}
      closeOnBackdrop={false}
    >
      <div className="hours-source" aria-busy={busy || loading}>
        <form onSubmit={(event) => {
          event.preventDefault()
          void save(() => syncHoursLink(id, url.trim()))
        }}>
          <label className="field">
            OneDrive link
            <input
              type="url" required data-autofocus autoComplete="off" spellCheck={false}
              placeholder={loading ? 'Loading…' : 'Paste the Excel sharing link here'}
              value={url} readOnly={loading || busy} onChange={(event) => setUrl(event.target.value)}
            />
          </label>
          <p>In OneDrive, choose Share → Copy link. The file must allow downloads without signing in.</p>
          <p>Hours are matched by NT and Submission and refreshed when you open Export Bills.</p>
          {link && (
            <p>
              <a href={link.url} target="_blank" rel="noopener noreferrer">Open Excel</a>
              {' · Last sync '}{new Date(link.uploaded_at).toLocaleString()}
              {' · '}{link.nt} #{link.nr}
            </p>
          )}
          <div className="actions">
            <button type="submit" className="primary" disabled={loading || busy || !url.trim() || !submission.extra_charge_id?.trim()}>
              {busy && <span className="spinner" />}
              {link?.url === url.trim() ? 'Sync now' : 'Link & sync'}
            </button>
            {link && (
              <button type="button" disabled={busy} onClick={() => void save(() => unlinkHours(id))}>
                Unlink and keep last import
              </button>
            )}
          </div>
          {!submission.extra_charge_id?.trim() && <p>Enter ID Extra charges in the submission before linking.</p>}
        </form>
        {error && <p className="collecting-hours-error" role="alert">{error}</p>}
        <section>
          <strong>Or upload from your computer</strong>
          <p>Excel (.xlsx or .xlsm) · Up to 25 MB. Uploading a file replaces any saved link.</p>
          <input
            ref={input} hidden type="file" accept=".xlsx,.xlsm"
            onChange={(event) => {
              const file = event.currentTarget.files?.[0]
              event.currentTarget.value = ''
              if (file) void save(() => uploadCollectingHours(id, file))
            }}
          />
          <button type="button" disabled={loading || busy} onClick={() => input.current?.click()}>
            Choose Excel file
          </button>
        </section>
      </div>
    </Drawer>
  )
}

function BillSelection({ scope, submission, onClose, onExport }: {
  scope: BillScope
  submission: Submission
  onClose: () => void
  onExport: (format: BillFormat, numbers: number[]) => void
}) {
  const [mode, setMode] = useState('current')
  const [custom, setCustom] = useState([scope.current])
  const selected = scope.groups.filter(({ nr }) => {
    if (mode === 'current') return nr === scope.current
    if (mode === 'through') return nr <= scope.current
    if (mode === 'custom') return custom.includes(nr)
    return true
  })
  const total = selected.reduce((sum, row) => sum + row.hours, 0)
  return (
    <Drawer
      eyebrow={submission.project_id}
      title="Export Bills"
      subtitle={`${submission.extra_charge_id} · Submission #${submission.versand_nr}`}
      onClose={onClose}
    >
      <div className="bill-selection">
        <label>
          Hours from the uploaded file
          <select data-autofocus value={mode} onChange={event => setMode(event.target.value)}>
            <option value="current">Current submission (#{scope.current} in file)</option>
            <option value="through">Up to and including #{scope.current}</option>
            <option value="all">All submissions for this NT</option>
            <option value="custom">Custom selection</option>
          </select>
        </label>
        {scope.groups.map(({ nr, hours }) => (
          <label className="bill-selection-row" key={nr}>
            <input
              type="checkbox"
              checked={selected.some(row => row.nr === nr)}
              disabled={mode !== 'custom'}
              onChange={event => setCustom(event.target.checked ? [...custom, nr] : custom.filter(n => n !== nr))}
            />
            Submission #{nr}
            <span>{hours} h</span>
          </label>
        ))}
        <strong className="bill-selection-row" aria-live="polite">
          Total hours <span>{Number(total.toFixed(6))} h</span>
        </strong>
        <div className="actions">
          {billFormats.map(({ format, label }) => (
            <button
              type="button"
              key={format}
              className={format === 'zip' ? 'primary' : ''}
              disabled={!selected.length}
              onClick={() => onExport(format, selected.map(row => row.nr))}
            >{label}</button>
          ))}
        </div>
      </div>
    </Drawer>
  )
}
