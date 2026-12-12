import { useEffect, useRef } from 'react'

/**
 * Phím tắt toàn trang. Phím đơn bị bỏ qua khi đang gõ trong ô nhập hoặc khi có ngăn kéo đang mở;
 * tổ hợp Ctrl/⌘ (`ctrl: true`) thì luôn chạy.
 */
export function useHotkey(
  key: string,
  handler: () => void,
  { ctrl = false, enabled = true }: { ctrl?: boolean; enabled?: boolean } = {},
) {
  const latest = useRef(handler)
  latest.current = handler

  useEffect(() => {
    if (!enabled) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key.toLowerCase() !== key || event.altKey || event.repeat) return
      if (ctrl !== (event.ctrlKey || event.metaKey)) return
      const target = event.target as Element
      const busy =
        target.closest('input, select, textarea') || document.querySelector('dialog[open]')
      if (!ctrl && busy) return
      event.preventDefault()
      latest.current()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [key, ctrl, enabled])
}
