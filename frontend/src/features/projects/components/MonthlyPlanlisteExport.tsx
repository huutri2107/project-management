import { useEffect, useState, type FormEvent } from 'react'

import { downloadMonthlyPlanliste, getMonthlyPlanlisteAvailability } from '../api/projects'
import { Icon } from '../../../shared/components/Icon'

function currentMonth() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
}

export function MonthlyPlanlisteExport({ projectId }: { projectId: string }) {
  const [month, setMonth] = useState(currentMonth)
  const [busy, setBusy] = useState(false)
  const [availability, setAvailability] = useState<{ month: string; available: boolean } | null>(null)
  const [error, setError] = useState('')
  const canDownload = availability?.month === month && availability.available

  useEffect(() => {
    const controller = new AbortController()
    setAvailability(null)
    setError('')
    if (!month) {
      return () => controller.abort()
    }
    getMonthlyPlanlisteAvailability(projectId, month, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setAvailability({ month, available: result.available })
      },
      () => {
        if (!controller.signal.aborted) setAvailability({ month, available: false })
      },
    )
    return () => controller.abort()
  }, [projectId, month])

  async function exportPlanliste(event: FormEvent) {
    event.preventDefault()
    if (busy || !month || !canDownload) return
    setBusy(true)
    setError('')
    try {
      await downloadMonthlyPlanliste(projectId, month)
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : ''
      if (message.includes('No drawings were first submitted in the selected month.')) {
        setAvailability({ month, available: false })
      } else {
        setError(message || 'Could not export the monthly Planliste.')
      }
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
      <button
        type="submit"
        className="btn small"
        disabled={busy || !month || !canDownload}
      >
        {busy ? <span className="spinner" /> : <Icon name="download" />}
        Monthly Planliste
      </button>
      {error && <span className="project-export-error" role="alert">{error}</span>}
    </form>
  )
}
