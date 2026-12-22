import { useMemo, useState } from 'react'
import { useWorkspaceKey } from '../../../shared/hooks/useWorkspaceKey'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'

import type { Submission } from '../../submissions'

function readHidden(key: string): Set<number> {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(key) ?? '[]')
    if (Array.isArray(ids)) return new Set(ids.filter(Number.isSafeInteger))
  } catch {
    // Storage may be disabled or contain an invalid preference.
  }
  return new Set()
}

export function useTimelineVisibility(
  submissions: Submission[],
  remember: (undo: () => void) => void,
  onDone: (submission: Submission) => Promise<void>,
) {
  const { today, isPast } = useSubmissionLock()
  const key = useWorkspaceKey('timeline.hiddenSubmissions')
  const [saved, setSaved] = useState(() => readHidden(key))
  // Use the entire workspace, including projects outside the current filters.
  const hideable = useMemo(
    () => new Set(submissions.filter(isPast).map((s) => s.submission_id)),
    [submissions, isPast],
  )
  const hidden = useMemo(() => new Set([...saved].filter((id) => hideable.has(id))), [hideable, saved])

  function save(ids: Set<number>) {
    setSaved(ids)
    try {
      if (ids.size) localStorage.setItem(key, JSON.stringify([...ids]))
      else localStorage.removeItem(key)
    } catch {
      // Visibility still works for this view when browser storage is unavailable.
    }
  }

  function change(ids: Set<number>) {
    if (ids.size === hidden.size && [...ids].every(id => hidden.has(id))) return
    remember(() => save(hidden))
    save(ids)
  }

  const canMarkDone = (submission: Submission) => submission.submission_date === today && !isPast(submission)

  return {
    hidden,
    canMarkDone,
    markDone: (submission: Submission) => {
      if (!canMarkDone(submission)) return
      if (saved.has(submission.submission_id)) save(hidden)
      void onDone(submission)
    },
    canHide: (id: number) => hideable.has(id),
    hide: (id: number) => {
      if (hideable.has(id)) change(new Set(hidden).add(id))
    },
    hideAll: () => change(new Set(hideable)),
    unhide: () => change(new Set()),
  }
}

export type TimelineVisibility = ReturnType<typeof useTimelineVisibility>
