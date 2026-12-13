import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type SyntheticEvent,
} from 'react'

import type { Submission } from '../../submissions'
import { STATUS } from '../../../shared/lib/codes'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import type { Tip } from './CardTooltip'

interface Props {
  submission: Submission
  style: CSSProperties
  dayWidth: number
  selected: boolean
  /** Vừa được tạo: nháy để dễ thấy */
  highlight: boolean
  onOpen: (id: number) => void
  onResizeDuration: (id: number, durationDays: number) => Promise<void>
  onTip: (tip: Tip | undefined) => void
}

/** Thanh thời lượng của một submission; kéo mép phải để đổi số ngày. */
export function TimelineCard(props: Props) {
  const { submission, selected, highlight, onOpen, onResizeDuration, onTip } = props
  const { submission_id, project_id, versand_nr, status, drawing_count } = submission
  const [previewDuration, setPreviewDuration] = useState<number | undefined>(undefined)
  const [saving, setSaving] = useState(false)
  const previewRef = useRef<number | undefined>(undefined)
  const drag = useRef<{ x: number; duration: number } | undefined>(undefined)
  const duration = previewDuration ?? submission.duration_days
  const width = Math.max(8, duration * props.dayWidth - 4)
  const durationLabel = plural(duration, 'day')
  const label = `${project_id}, submission #${versand_nr}, ${formatDate(
    submission.submission_date,
  )}, ${durationLabel}, status ${status} ${STATUS[status].label}, ${plural(drawing_count, 'drawing')}`

  useEffect(() => {
    if (previewDuration === submission.duration_days) {
      previewRef.current = undefined
      setPreviewDuration(undefined)
    }
  }, [previewDuration, submission.duration_days])

  const showTip = (event: SyntheticEvent) =>
    onTip({
      submission: { ...submission, duration_days: duration },
      anchor: event.currentTarget.getBoundingClientRect(),
    })
  const hideTip = () => onTip(undefined)

  function setDurationPreview(days: number) {
    previewRef.current = days
    setPreviewDuration(days)
  }

  async function saveDuration(days: number) {
    if (days === submission.duration_days) {
      setDurationPreview(submission.duration_days)
      return
    }
    setSaving(true)
    try {
      await onResizeDuration(submission_id, days)
      setDurationPreview(days)
    } catch {
      setDurationPreview(submission.duration_days)
    } finally {
      setSaving(false)
    }
  }

  function handlePointerDown(event: PointerEvent<HTMLSpanElement>) {
    if (event.button !== 0 || saving) return
    event.preventDefault()
    event.stopPropagation()
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, duration }
  }

  function handlePointerMove(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId) || !drag.current) return
    event.stopPropagation()
    const change = Math.round((event.clientX - drag.current.x) / props.dayWidth)
    setDurationPreview(Math.max(1, Math.min(365, drag.current.duration + change)))
  }

  function handlePointerUp(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
    event.stopPropagation()
    const next = previewRef.current ?? duration
    drag.current = undefined
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    void saveDuration(next)
  }

  function handlePointerCancel(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
    drag.current = undefined
    setDurationPreview(submission.duration_days)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLSpanElement>) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    event.preventDefault()
    event.stopPropagation()
    const change = event.key === 'ArrowRight' ? 1 : -1
    void saveDuration(Math.max(1, Math.min(365, duration + change)))
  }

  return (
    <div
      className={[
        'tl-card',
        `status-${status.toLowerCase()}`,
        selected && 'selected',
        highlight && 'highlight',
      ]
        .filter(Boolean)
        .join(' ')}
      style={{ ...props.style, width }}
      title={label}
      onMouseEnter={showTip}
      onMouseLeave={hideTip}
      onFocus={showTip}
      onBlur={hideTip}
    >
      <button
        type="button"
        className="tl-card-open"
        aria-label={label}
        onClick={() => {
          hideTip()
          onOpen(submission_id)
        }}
      >
        <span className="tl-card-top">
          <i className="tl-status">{status}</i>
        </span>
      </button>
      <span
        className="tl-resize"
        role="slider"
        tabIndex={saving ? -1 : 0}
        aria-label={`Resize submission #${versand_nr}`}
        aria-valuemin={1}
        aria-valuemax={365}
        aria-valuenow={duration}
        aria-valuetext={plural(duration, 'day')}
        title={`${durationLabel}; drag or use arrow keys to resize`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
        onKeyDown={handleKeyDown}
      />
    </div>
  )
}
