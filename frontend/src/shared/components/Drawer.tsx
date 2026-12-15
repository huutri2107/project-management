import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from 'react'

import { Icon } from './Icon'
import { ResizeHandle } from './ResizeHandle'

interface Props {
  /** Dòng nhỏ phía trên tiêu đề */
  eyebrow?: ReactNode
  title: ReactNode
  subtitle?: ReactNode
  centerLabel?: ReactNode
  /** Hàng nút cố định ở đáy */
  footer?: ReactNode
  /** Gần hết bề ngang, cho form nhiều cột */
  wide?: boolean
  /** Bấm ra ngoài có đóng không (tắt đi với form đang nhập) */
  closeOnBackdrop?: boolean
  onClose: () => void
  onKeyDown?: (event: KeyboardEvent) => void
  children: ReactNode
}

/**
 * Ngăn kéo bên phải. Dùng <dialog> nên trình duyệt tự giữ focus và chặn phần phía sau.
 * Phần tử con có `data-autofocus` được focus khi mở.
 */
export function Drawer({
  eyebrow,
  title,
  subtitle,
  centerLabel,
  footer,
  wide,
  closeOnBackdrop = true,
  onClose,
  onKeyDown,
  children,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current!
    if (!dialog.open) dialog.showModal()
    // Trình duyệt tự focus nút đầu tiên (nút Đóng); đưa về chỗ hữu ích hơn
    const target = dialog.querySelector<HTMLElement>('[data-autofocus]') ?? dialog
    target.focus()
    return () => dialog.close()
  }, [])

  function handleKeyDown(event: KeyboardEvent) {
    onKeyDown?.(event)
    // Tự xử lý Esc để nơi gọi quyết định có đóng hay không
    if (event.key !== 'Escape' || event.defaultPrevented) return
    event.preventDefault()
    onClose()
  }

  return (
    <dialog
      ref={ref}
      className={wide ? 'drawer xl' : 'drawer'}
      tabIndex={-1}
      aria-labelledby={titleId}
      onKeyDown={handleKeyDown}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onMouseDown={(event) => {
        // Sự kiện nhắm đúng <dialog> nghĩa là bấm vào lớp mờ bên ngoài
        if (closeOnBackdrop && event.target === event.currentTarget) onClose()
      }}
    >
      <div className="drawer-panel">
        <header className="drawer-header">
          <div>
            {eyebrow && <p className="drawer-eyebrow">{eyebrow}</p>}
            <h2 id={titleId}>{title}</h2>
            {subtitle && <p>{subtitle}</p>}
          </div>
          <button
            type="button"
            className="ghost icon-button"
            aria-label="Close"
            title="Close (Esc)"
            onClick={onClose}
          >
            <Icon name="close" />
          </button>
          {centerLabel && <strong className="drawer-header-center">{centerLabel}</strong>}
        </header>
        <div className="drawer-body">{children}</div>
        {footer && <footer className="drawer-footer">{footer}</footer>}
      </div>
      {/* Form rộng và ngăn chi tiết nhớ bề rộng riêng */}
      <ResizeHandle
        label="Resize panel"
        variable={wide ? '--drawer-wide-width' : '--drawer-width'}
        edge="left"
        min={wide ? 880 : 420}
        max={wide ? 1800 : 960}
      />
    </dialog>
  )
}
