import { useLayoutEffect, useRef, type KeyboardEvent, type PointerEvent } from 'react'

const KEY_STEP = 16

interface Props {
  label: string
  /** Biến CSS giữ bề rộng (px) của khối chứa tay kéo, ví dụ '--sidebar-width' */
  variable: string
  /** Tay kéo nằm ở mép nào của khối */
  edge: 'left' | 'right'
  min: number
  max: number
}

/** Mép kéo được để đổi bề rộng một khối. Bề rộng được nhớ trong trình duyệt; bấm đúp để về mặc định. */
export function ResizeHandle({ label, variable, edge, min, max }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  /** Vị trí chuột và bề rộng lúc bắt đầu kéo */
  const start = useRef({ x: 0, width: 0 })
  const storageKey = `width:${variable}`
  // Kéo ra xa khối (về phía mép đặt tay kéo) thì khối rộng ra
  const outward = edge === 'right' ? 1 : -1

  const currentWidth = () => ref.current!.parentElement!.getBoundingClientRect().width

  function resize(width: number) {
    const next = Math.round(Math.min(max, Math.max(min, width)))
    document.documentElement.style.setProperty(variable, `${next}px`)
    localStorage.setItem(storageKey, String(next))
  }

  function reset() {
    document.documentElement.style.removeProperty(variable)
    localStorage.removeItem(storageKey)
  }

  useLayoutEffect(() => {
    const stored = Number(localStorage.getItem(storageKey))
    if (stored) resize(stored)
  }, [])

  function handlePointerDown(event: PointerEvent) {
    if (event.button !== 0) return
    event.preventDefault() // không bôi đen chữ khi kéo
    ref.current!.setPointerCapture(event.pointerId)
    start.current = { x: event.clientX, width: currentWidth() }
  }

  function handlePointerMove(event: PointerEvent) {
    if (!ref.current!.hasPointerCapture(event.pointerId)) return
    resize(start.current.width + (event.clientX - start.current.x) * outward)
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    event.preventDefault()
    event.stopPropagation()
    const step = event.key === 'ArrowRight' ? KEY_STEP : -KEY_STEP
    resize(currentWidth() + step * outward)
  }

  return (
    <div
      ref={ref}
      className={`resize-handle ${edge}`}
      role="separator"
      aria-orientation="vertical"
      aria-label={label}
      title="Drag to resize, double-click to reset"
      tabIndex={0}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onDoubleClick={reset}
      onKeyDown={handleKeyDown}
    />
  )
}
