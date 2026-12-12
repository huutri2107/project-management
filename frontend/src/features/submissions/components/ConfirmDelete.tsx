import { useState, type KeyboardEvent } from 'react'

import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'

interface Props {
  question: string
  /** Chữ trên nút xoá */
  action: string
  /** Xoá; ném lỗi thì khung giữ nguyên và hiện lỗi */
  onConfirm: () => Promise<void>
  onCancel: () => void
}

/** Hỏi lại ngay tại chỗ trước khi xoá. Esc là huỷ, không đóng luôn ngăn kéo. */
export function ConfirmDelete({ question, action, onConfirm, onCancel }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error>()

  async function confirm() {
    setBusy(true)
    setError(undefined)
    try {
      await onConfirm()
    } catch (caught) {
      setError(caught as Error)
      setBusy(false)
    }
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    onCancel()
  }

  return (
    <div className="confirm-delete" role="alertdialog" aria-label={question} onKeyDown={handleKeyDown}>
      <p>{question}</p>
      {error && <ErrorMessage error={error} />}
      <div className="actions">
        <button type="button" autoFocus onClick={onCancel}>
          Cancel
        </button>
        <button type="button" className="danger" disabled={busy} onClick={confirm}>
          {busy ? <span className="spinner" /> : <Icon name="trash" />}
          {action}
        </button>
      </div>
    </div>
  )
}
