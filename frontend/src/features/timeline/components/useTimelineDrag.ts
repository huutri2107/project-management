import { useEffect, useRef, type PointerEvent } from 'react'

import { formatDate, fromDay, toDay } from '../../../shared/lib/dates'
import type { DurationAnchor } from '../../submissions/api/submissions'

type Mode = 'move' | DurationAnchor

interface Options {
  dayWidth: number
  date: string
  duration: number
  top: number
  bounds: { min: number; max: number }
  onDropTop: (top: number) => void
  onDropDate: (date: string) => void
  onResize: (duration: number, anchor: DurationAnchor) => void
  onStart: () => void
  saving: boolean
}

interface Drag {
  pointer: number
  x: number
  y: number
  mode: Mode
  axis?: 'x' | 'y'
  frame?: number
  dx: number
  dy: number
  cleanup: () => void
}

const translate = (x: number, y: number) => `translate3d(${x}px, ${y}px, 0)`

/** Move only the active bar during a gesture. Commit dates and lane placement once on release. */
export function useTimelineDrag(options: Options) {
  const { dayWidth, duration, date, top, bounds } = options
  const card = useRef<HTMLDivElement>(null)
  const drag = useRef<Drag | undefined>(undefined)
  const suppressClick = useRef(false)
  const settling = useRef<Animation | undefined>(undefined)

  useEffect(() => () => {
    drag.current?.cleanup()
    settling.current?.cancel()
  }, [])

  function start(event: PointerEvent<HTMLElement>, mode: Mode) {
    if (event.button !== 0 || !event.isPrimary || options.saving || drag.current) return
    event.preventDefault()
    event.stopPropagation()
    const handle = event.currentTarget
    const pointer = event.pointerId
    handle.setPointerCapture(pointer)
    settling.current?.cancel()
    suppressClick.current = false
    options.onStart()

    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.preventDefault()
        cancel()
      }
    }
    window.addEventListener('keydown', escape)
    const current: Drag = {
      pointer, mode, x: event.clientX, y: event.clientY, dx: 0, dy: 0,
      cleanup() {
        if (current.frame !== undefined) cancelAnimationFrame(current.frame)
        window.removeEventListener('keydown', escape)
        if (handle.hasPointerCapture(pointer)) handle.releasePointerCapture(pointer)
        const el = card.current
        if (el) {
          el.style.removeProperty('transform')
          el.style.removeProperty('--drag-width')
          delete el.dataset.drag
          delete el.dataset.dragLabel
        }
      },
    }
    drag.current = current
  }

  function cancel() {
    const current = drag.current
    drag.current = undefined
    current?.cleanup()
  }

  function update(event: PointerEvent<HTMLElement>) {
    const current = drag.current
    if (!current || event.pointerId !== current.pointer) return
    const dx = event.clientX - current.x
    const dy = event.clientY - current.y
    if (!current.axis) {
      if (Math.max(Math.abs(dx), Math.abs(dy)) < 3) return
      current.axis = Math.abs(dy) >= Math.abs(dx) ? 'y' : 'x'
      suppressClick.current = true
    }
    // A small sideways wobble, or starting near a resize handle, must not
    // permanently lock a downward gesture to the date axis.
    if (Math.abs(dy) > Math.abs(dx) * 1.5 && Math.abs(dy) >= 6) current.axis = 'y'
    if (Math.abs(dx) > Math.abs(dy) * 1.5 && Math.abs(dx) >= 6) current.axis = 'x'
    current.dx = current.axis === 'x' ? dx : 0
    current.dy = current.axis === 'y' ? Math.min(bounds.max - top, Math.max(bounds.min - top, dy)) : 0
    if (current.axis === 'x' && current.mode !== 'move') {
      const sign = current.mode === 'start' ? 1 : -1
      // For resize, dx represents the width change, regardless of which edge is held.
      current.dx = Math.max((1 - duration) * dayWidth, Math.min((365 - duration) * dayWidth, dx * sign))
    }
    return current
  }

  function paint(current: Drag) {
    current.frame = undefined
    const el = card.current
    if (!el || drag.current !== current) return
    const { dx, dy } = current
    const mode = current.axis === 'y' ? 'move' : current.mode
    const days = Math.round(dx / dayWidth)
    el.dataset.drag = mode
    if (current.axis === 'y') delete el.dataset.dragLabel
    if (mode === 'move' && current.mode !== 'move') el.style.removeProperty('--drag-width')
    if (mode === 'move') {
      el.style.transform = translate(dx, dy)
      if (current.axis === 'x') el.dataset.dragLabel = formatDate(fromDay(toDay(date) + days))
    } else {
      el.style.setProperty('--drag-width', `${Math.max(8, duration * dayWidth - 4 + dx)}px`)
      el.style.transform = translate(mode === 'end' ? -dx : 0, 0)
      const edgeDay = toDay(date) + (mode === 'start' ? days : 1 - duration - days)
      el.dataset.dragLabel = formatDate(fromDay(edgeDay)) + ' · ' + (duration + days) + 'd'
    }
  }

  function onPointerMove(event: PointerEvent<HTMLElement>) {
    const current = update(event)
    if (current && current.frame === undefined) {
      current.frame = requestAnimationFrame(() => paint(current))
    }
  }

  function onPointerUp(event: PointerEvent<HTMLElement>) {
    if (event.pointerId !== drag.current?.pointer) return
    const current = update(event)
    cancel()
    if (!current) return
    const { mode, dx, dy } = current
    if (current.axis === 'y') {
      if (dy) options.onDropTop(top + dy)
      return
    }
    const days = Math.round(dx / dayWidth)
    if (mode !== 'move') {
      if (days) options.onResize(duration + days, mode)
      return
    }

    if (days) options.onDropDate(fromDay(toDay(date) + days))

    // Ease only the last few pixels into place. Never interpolate behind the pointer.
    const x = dx - days * dayWidth
    if (x && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      settling.current = card.current?.animate(
        [{ transform: translate(x, 0) }, { transform: translate(0, 0) }],
        { duration: 120, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' },
      )
    }
  }

  function bind(mode: Mode) {
    return {
      onPointerDown: (event: PointerEvent<HTMLElement>) => start(event, mode),
      onPointerMove,
      onPointerUp,
      onPointerCancel: cancel,
      onLostPointerCapture: cancel,
    }
  }

  return { card, bind, drag, suppressClick }
}
