import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import type { Submission } from '../api/submissions'
import { useWorkspaceKey } from '../../../shared/hooks/useWorkspaceKey'
import { todayIso } from '../../../shared/lib/dates'

export type DatedSubmission = Pick<Submission, 'submission_id' | 'submission_date'>

interface Lock {
  today: string
  enabled: boolean
  setEnabled: (enabled: boolean) => void
  isPast: (submission: DatedSubmission) => boolean
  isLocked: (submission: DatedSubmission) => boolean
  setDone: (submission: DatedSubmission, done: boolean) => void
}

// Only today's exceptions need storing. Older dates are already past by definition.
function readDone(key: string) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null')
    if (typeof saved?.date === 'string' && Array.isArray(saved.ids)) {
      return { date: saved.date as string, ids: new Set<number>(saved.ids.filter(Number.isSafeInteger)) }
    }
  } catch {
    // The timeline also works without browser storage.
  }
  return { date: '', ids: new Set<number>() }
}

const SubmissionLock = createContext<Lock | null>(null)

export function useSubmissionLock() {
  const lock = useContext(SubmissionLock)
  if (!lock) throw new Error('SubmissionLockProvider is required.')
  return lock
}

export function SubmissionLockProvider({ children }: { children: ReactNode }) {
  const key = useWorkspaceKey('timeline.lockOldSubmissions')
  const [enabled, setEnabled] = useState(() => {
    try { return localStorage.getItem(key) !== 'false' } catch { return true }
  })
  const [today, setToday] = useState(todayIso)
  const doneKey = useWorkspaceKey('timeline.doneToday')
  const [completed, setCompleted] = useState(() => readDone(doneKey))
  const latest = useRef(completed)

  useEffect(() => {
    const sync = (event: StorageEvent) => {
      if (event.key === key || event.key === null) setEnabled(event.newValue !== 'false')
      if (event.key === doneKey || event.key === null) {
        latest.current = readDone(doneKey)
        setCompleted(latest.current)
      }
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [key, doneKey])

  useEffect(() => {
    const refresh = () => setToday(todayIso())
    const midnight = new Date()
    midnight.setHours(24, 0, 0, 0)
    const timer = window.setTimeout(refresh, midnight.getTime() - Date.now())
    document.addEventListener('visibilitychange', refresh)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [today])

  function change(enabled: boolean) {
    setEnabled(enabled)
    try { localStorage.setItem(key, String(enabled)) } catch {
      // The setting still works in this tab without browser storage.
    }
  }

  function setDone({ submission_id: id, submission_date: date }: DatedSubmission, done: boolean) {
    if (date !== todayIso()) return
    const ids = new Set(latest.current.date === date ? latest.current.ids : [])
    if (done) ids.add(id)
    else ids.delete(id)
    latest.current = { date, ids }
    setCompleted(latest.current)
    try {
      localStorage.setItem(doneKey, JSON.stringify({ date, ids: [...ids] }))
    } catch {
      // Keep the change for the current tab.
    }
  }

  const isPast = useCallback(({ submission_id: id, submission_date: date }: DatedSubmission) =>
    date < today || (date === today && completed.date === today && completed.ids.has(id)),
  [today, completed])
  const isLocked = (submission: DatedSubmission) => enabled && isPast(submission)
  return (
    <SubmissionLock.Provider value={{ today, enabled, setEnabled: change, isPast, isLocked, setDone }}>
      {children}
    </SubmissionLock.Provider>
  )
}
