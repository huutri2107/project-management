import { useEffect, useRef, useState, type KeyboardEvent } from 'react'

/** Đóng/mở một khung nổi: đóng khi bấm ra ngoài hoặc nhấn Esc. `rootProps` gắn vào khối bọc cả nút và khung. */
export function usePopover() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    function onMouseDown(event: MouseEvent) {
      if (!ref.current!.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onMouseDown)
    return () => document.removeEventListener('mousedown', onMouseDown)
  }, [open])

  /** Đóng và trả focus về nút mở */
  function close() {
    setOpen(false)
    ref.current!.querySelector('button')!.focus()
  }

  function onKeyDown(event: KeyboardEvent) {
    if (!open || event.key !== 'Escape') return
    // Chỉ đóng khung nổi, không đóng luôn panel đang chứa nó
    event.preventDefault()
    event.stopPropagation()
    close()
  }

  return { open, setOpen, close, rootProps: { ref, onKeyDown } }
}
