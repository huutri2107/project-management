import { useMemo, useState } from 'react'
import { useWorkspaceKey } from '../../../shared/hooks/useWorkspaceKey'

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

export function useTimelineVisibility(submissions: Submission[], today: string) {
  const key = useWorkspaceKey('timeline.hiddenSubmissions')
  const [saved, setSaved] = useState(() => readHidden(key))
  // Use the entire workspace, including projects outside the current filters.
  const hideable = useMemo(
    () => new Set(submissions.filter((s) => s.submission_date <= today).map((s) => s.submission_id)),
    [submissions, today],
  )
  const hidden = useMemo(() => new Set([...saved].filter((id) => hideable.has(id))), [hideable, saved])

  const isPast = (submission: Submission) => submission.submission_date < today

  function save(ids: Set<number>) {
    setSaved(ids)
    try {
      if (ids.size) localStorage.setItem(key, JSON.stringify([...ids]))
      else localStorage.removeItem(key)
    } catch {
      // Visibility still works for this view when browser storage is unavailable.
    }
  }

  return {
    hidden,
    isPast,
    canHide: (id: number) => hideable.has(id),
    hide: (id: number) => save(new Set(hidden).add(id)),
    hideAll: () => {
      const next = new Set(hidden)
      for (const submission of submissions) {
        if (isPast(submission)) next.add(submission.submission_id)
      }
      save(next)
    },
    unhide: () => save(new Set()),
  }
}

export type TimelineVisibility = ReturnType<typeof useTimelineVisibility>
