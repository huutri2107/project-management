import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useWorkspaceKey } from '../../../shared/hooks/useWorkspaceKey'

import { arrangeTops, type Placed, type Zoom, ZOOMS } from './layout'

type Positions = Record<number, number>

function readPositions(key: string): Positions {
  try {
    const data = JSON.parse(localStorage.getItem(key) ?? '{}')
    if (data && typeof data === 'object' && !Array.isArray(data)) return data
  } catch {
    // Start with automatic placement if storage is unavailable.
  }
  return {}
}

/** Store a fraction of the usable project height so positions survive resizing and zoom. */
export function useTimelinePositions(projectId: string, cards: Placed[], height: number, zoom: Zoom, teamSpace: number) {
  const key = useWorkspaceKey(`timeline.positions:${projectId}`)
  const [positions, setPositions] = useState(() => readPositions(key))
  const track = useRef<HTMLDivElement>(null)
  const [trackHeight, setTrackHeight] = useState(height)

  useLayoutEffect(() => {
    const element = track.current!
    const measure = () => setTrackHeight(element.getBoundingClientRect().height)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // The automatic lanes are centered within the project track.
  const offset = (height - trackHeight) / 2
  const min = offset + teamSpace
  const max = height - ZOOMS[zoom].cardHeight - offset
  const laneHeight = ZOOMS[zoom].cardHeight + teamSpace
  const bounds = useMemo(() => ({ min, max, laneHeight }), [min, max, laneHeight])
  const placed = useMemo(() => {
    const adjusted = cards.map((card) => {
      const ratio = positions[card.submission.submission_id]
      if (!Number.isFinite(ratio) || ratio < 0 || ratio > 1) return card
      return { ...card, top: min + ratio * (max - min) }
    })
    return arrangeTops(adjusted, bounds)
  }, [cards, positions, min, max, bounds])

  function saveTop(id: number, top: number) {
    if (max <= min) return
    const dropped = placed.map((card) => card.submission.submission_id === id ? { ...card, top } : card)
    const arranged = arrangeTops(dropped, bounds, id)
    const next = { ...positions }
    const shifts = new Map<number, number>()
    for (const [index, card] of arranged.entries()) {
      const cardId = card.submission.submission_id
      if (card.top === placed[index].top && card.top === cards[index].top) continue
      next[cardId] = Math.max(0, Math.min(1, (card.top - min) / (max - min)))
      if (cardId !== id && card.top !== placed[index].top) shifts.set(cardId, placed[index].top - card.top)
    }
    // Only the displaced neighbors ease into place. The active bar stays under the pointer.
    if (shifts.size && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      track.current?.querySelectorAll<HTMLElement>('[data-submission-id]').forEach((element) => {
        const delta = shifts.get(Number(element.dataset.submissionId))
        if (delta) element.animate(
          [{ translate: '0 ' + delta + 'px' }, { translate: '0 0' }],
          { duration: 150, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' },
        )
      })
    }
    persist(next)
  }

  function persist(next: Positions) {
    setPositions(next)
    try {
      if (Object.keys(next).length) localStorage.setItem(key, JSON.stringify(next))
      else localStorage.removeItem(key)
    } catch {
      // Keep the position for this view even if browser storage is disabled.
    }
  }

  function moveGroup(ids: Set<number>, dy: number) {
    if (max <= min) return () => {}
    const next = { ...positions }
    for (const { submission, top } of placed) {
      if (ids.has(submission.submission_id)) {
        next[submission.submission_id] = Math.max(0, Math.min(1, (top + dy - min) / (max - min)))
      }
    }
    persist(next)
    return () => persist(positions)
  }

  return { track, placed, saveTop, bounds, moveGroup, restorePositions: () => persist(positions) }
}
