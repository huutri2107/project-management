import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointer, type RefObject } from 'react'
import type { Submission } from '../../submissions'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'

export type MoveGroup = (items: Submission[], days: number, restore: () => void) => Promise<void>
export type GroupRows = RefObject<Map<string, (ids: Set<number>, dy: number) => () => void>>
type Box = { left: number; top: number; width: number; height: number }

export function useTimelineSelection(
  submissions: Submission[], hidden: ReadonlySet<number>, dayWidth: number, move: MoveGroup,
) {
  const { enabled, isPast } = useSubmissionLock()
  const rows: GroupRows = useRef(new Map())
  const cancel = useRef<(() => void) | undefined>(undefined)
  const [box, setBox] = useState<Box>()
  const [ids, setIds] = useState<number[]>([])
  const [hint, setHint] = useState('')
  const [saving, setSaving] = useState(false)
  const eligible = useMemo(() => new Map(submissions
    .filter(s => !hidden.has(s.submission_id) && !(enabled && isPast(s)))
    .map(s => [s.submission_id, s])), [submissions, hidden, enabled, isPast])
  const selection = useMemo(() => new Set(ids.filter(id => eligible.has(id))), [ids, eligible])

  // Hidden/filtered bars must not silently rejoin the selection later.
  useEffect(() => {
    if (selection.size !== ids.length) setIds([...selection])
  }, [selection, ids.length])

  useEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      cancel.current?.()
      setIds([])
    }
    window.addEventListener('keydown', escape)
    return () => {
      window.removeEventListener('keydown', escape)
      cancel.current?.()
    }
  }, [dayWidth, enabled, isPast])

  function start(event: ReactPointer<HTMLDivElement>) {
    if (event.button !== 0 || !event.isPrimary || event.pointerType !== 'mouse') return false
    const target = event.target as HTMLElement
    if (!target.closest('.tl-track')) return false
    const hit = target.closest<HTMLElement>('.tl-card')
    const moving = !!hit && selection.size > 1 && selection.has(Number(hit.dataset.submissionId))
    if (saving || cancel.current) {
      event.stopPropagation()
      return false
    }
    if (hit && !moving) {
      if (ids.length) setIds([])
      return false
    }
    event.preventDefault()
    event.stopPropagation()
    const root = event.currentTarget
    const canvas = root.querySelector<HTMLElement>('.tl-canvas')!
    const pointer = event.pointerId
    const origin = canvas.getBoundingClientRect()
    const label = canvas.querySelector('.tl-header > .tl-label')!.getBoundingClientRect()
    const viewport = root.getBoundingClientRect()
    const x = event.clientX - origin.left
    const y = event.clientY - origin.top
    const bars = Array.from(canvas.querySelectorAll<HTMLElement>('.tl-card:not([data-busy]):not(.is-locked)'))
      .flatMap(el => {
        const id = Number(el.dataset.submissionId)
        if (!eligible.has(id) || (moving && !selection.has(id))) return []
        const rect = el.getBoundingClientRect()
        return [{ el, id, left: rect.left - origin.left, right: rect.right - origin.left,
          top: rect.top - origin.top, bottom: rect.bottom - origin.top }]
      })
    if (moving && bars.length !== selection.size) return false
    const min = Math.max(...bars.map(({ el }) => Number(el.dataset.minShift)))
    const max = Math.min(...bars.map(({ el }) => Number(el.dataset.maxShift)))
    let days = 0
    let vertical = 0
    let started = false
    if (!moving) setIds([])

    function update(e: PointerEvent) {
      if (e.pointerId !== pointer) return
      const rect = canvas.getBoundingClientRect()
      const clientX = moving ? e.clientX : Math.max(label.right, Math.min(viewport.right, e.clientX))
      const clientY = moving ? e.clientY : Math.max(label.bottom, Math.min(viewport.bottom, e.clientY))
      const dx = clientX - rect.left - x
      const dy = clientY - rect.top - y
      if (!started && Math.max(Math.abs(dx), Math.abs(dy)) < 4) return
      started = true
      if (!moving) {
        const left = x + Math.min(0, dx), top = y + Math.min(0, dy)
        const width = Math.abs(dx), height = Math.abs(dy)
        setBox({ left, top, width, height })
        const next = bars.filter(b => b.right >= left && b.left <= left + width &&
          b.bottom >= top && b.top <= top + height).map(b => b.id)
        setIds(old => old.length === next.length && old.every((id, i) => next[i] === id) ? old : next)
        return
      }
      days = Math.round(dx / dayWidth)
      vertical = Math.abs(dy) < 4 ? 0 : Math.max(min, Math.min(max, dy))
      for (const { el } of bars) {
        el.dataset.drag = 'move'
        el.style.transform = 'translate3d(' + dx + 'px,' + vertical + 'px,0)'
      }
      setHint(selection.size + ' selected · ' + (days > 0 ? '+' : '') + days + ' days · Esc to cancel')
    }

    function cleanup() {
      cancel.current = undefined
      root.removeEventListener('pointermove', update)
      root.removeEventListener('pointerup', finish)
      root.removeEventListener('pointercancel', cleanup)
      root.removeEventListener('lostpointercapture', cleanup)
      window.removeEventListener('blur', cleanup)
      if (root.hasPointerCapture(pointer)) root.releasePointerCapture(pointer)
      if (moving) for (const { el } of bars) {
        delete el.dataset.drag
        el.style.removeProperty('transform')
      }
      setBox(undefined)
      setHint('')
    }

    function finish(e: PointerEvent) {
      if (e.pointerId !== pointer) return
      update(e)
      cleanup()
      if (!moving || (!days && !vertical)) return
      const items = bars.map(b => eligible.get(b.id)!)
      const restore: Array<() => void> = []
      for (const pid of new Set(items.map(s => s.project_id))) {
        const reposition = rows.current.get(pid)
        if (reposition) restore.push(reposition(selection, vertical))
      }
      setSaving(true)
      void move(items, days, () => restore.forEach(reset => reset())).finally(() => setSaving(false))
    }

    cancel.current = cleanup
    root.setPointerCapture(pointer)
    root.addEventListener('pointermove', update)
    root.addEventListener('pointerup', finish)
    root.addEventListener('pointercancel', cleanup)
    root.addEventListener('lostpointercapture', cleanup)
    window.addEventListener('blur', cleanup)
    return true
  }

  return { start, rows, selection, box, hint: hint || (selection.size
    ? selection.size + ' selected · Drag to move · Esc to clear · Ctrl+Z to undo' : '') }
}
