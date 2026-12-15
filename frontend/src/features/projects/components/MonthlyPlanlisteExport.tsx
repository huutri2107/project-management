import { useState, type FormEvent } from 'react'

import { downloadMonthlyPlanliste } from '../api/projects'
import { Icon } from '../../../shared/components/Icon'

function currentMonth() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
}

export function MonthlyPlanlisteExport({ projectId }: { projectId: string }) {
  const [month, setMonth] = useState(currentMonth)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function exportPlanliste(event: FormEvent) {
    event.preventDefault()
    if (busy || !month) return
    setBusy(true)
    setError('')
    try {
      await downloadMonthlyPlanliste(projectId, month)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not export the monthly Planliste.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="project-monthly-export" onSubmit={exportPlanliste}>
      <label>
        <span className="sr-only">Month for {projectId} monthly Planliste</span>
        <input type="month" value={month} onChange={(event) => setMonth(event.target.value)} />
      </label>
      <button type="submit" className="btn small" disabled={busy || !month}>
        {busy ? <span className="spinner" /> : <Icon name="download" />}
        Monthly Planliste
      </button>
      {error && <span className="project-export-error" role="alert">{error}</span>}
    </form>
  )
}
