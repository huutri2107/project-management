import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type SyntheticEvent,
} from 'react'
import { createPortal } from 'react-dom'

import type { Submission } from '../../submissions'
import { STATUS } from '../../../shared/lib/codes'
import { formatDate, fromDay, toDay, todayIso } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import type { Tip } from './CardTooltip'
import type { DurationAnchor } from '../../submissions/api/submissions'
import { Icon } from '../../../shared/components/Icon'

interface Props {
  submission: Submission
  style: CSSProperties
  dayWidth: number
  selected: boolean
  /** Vừa được tạo: nháy để dễ thấy */
  highlight: boolean
  onOpen: (id: number) => void
  onResizeDuration: (id: number, durationDays: number, anchor: DurationAnchor) => Promise<void>
  onMoveDate: (id: number, submissionDate: string) => Promise<void>
  onDuplicate: (id: number) => Promise<void>
  onDelete: (id: number) => Promise<void>
  onTip: (tip: Tip | undefined) => void
}

/** Kéo thân thanh để dời ngày; kéo hai đầu để đổi thời lượng. */
export function TimelineCard(props: Props) {
  const { submission, selected, highlight, onOpen, onResizeDuration, onMoveDate, onDuplicate, onDelete, onTip } = props
  const { submission_id, project_id, versand_nr, subject, status, drawing_count, additional_cost } = submission
  const [previewDuration, setPreviewDuration] = useState<number | undefined>(undefined)
  const [resizeAnchor, setResizeAnchor] = useState<DurationAnchor>('start')
  const [previewDateOffset, setPreviewDateOffset] = useState(0)
  const [saving, setSaving] = useState(false)
  const [contextMenu, setContextMenu] = useState<{ x: number; y: number }>()
  const previewRef = useRef<number | undefined>(undefined)
  const drag = useRef<{ x: number; duration: number; anchor: DurationAnchor } | undefined>(undefined)
  const moveDrag = useRef<{ x: number } | undefined>(undefined)
  const moveOffset = useRef(0)
  const suppressClick = useRef(false)
  const duration = previewDuration ?? submission.duration_days
  const width = Math.max(8, duration * props.dayWidth - 4)
  const resizeLeftShift =
    resizeAnchor === 'end' ? (submission.duration_days - duration) * props.dayWidth : 0
  const durationLabel = plural(duration, 'day')
  const label = `${project_id}, submission #${versand_nr}${subject ? `, ${subject}` : ''}, ${formatDate(
    submission.submission_date,
  )}, ${durationLabel}, status ${status} ${STATUS[status].label}, ${plural(drawing_count, 'drawing')}`

  useEffect(() => {
    if (previewDuration === submission.duration_days) {
      previewRef.current = undefined
      setPreviewDuration(undefined)
    }
  }, [previewDuration, submission.duration_days])

  useEffect(() => {
    if (!contextMenu) return
    function closeOnEscape(event: globalThis.KeyboardEvent) {
      if (event.key === 'Escape') setContextMenu(undefined)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [contextMenu])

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

  async function saveDuration(days: number, anchor: DurationAnchor) {
    if (days === submission.duration_days) {
      setDurationPreview(submission.duration_days)
      return
    }
    setSaving(true)
    try {
      await onResizeDuration(submission_id, days, anchor)
      setDurationPreview(days)
    } catch {
      setDurationPreview(submission.duration_days)
    } finally {
      setSaving(false)
    }
  }

  function handlePointerDown(event: PointerEvent<HTMLSpanElement>, anchor: DurationAnchor) {
    if (event.button !== 0 || saving) return
    event.preventDefault()
    event.stopPropagation()
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, duration, anchor }
    setResizeAnchor(anchor)
  }

  function handlePointerMove(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId) || !drag.current) return
    event.stopPropagation()
    const direction = drag.current.anchor === 'start' ? 1 : -1
    const change = direction * Math.round((event.clientX - drag.current.x) / props.dayWidth)
    setDurationPreview(Math.max(1, Math.min(365, drag.current.duration + change)))
  }

  function handlePointerUp(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
    event.stopPropagation()
    const next = previewRef.current ?? duration
    const anchor = drag.current?.anchor ?? 'start'
    drag.current = undefined
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    void saveDuration(next, anchor)
  }

  function handlePointerCancel(event: PointerEvent<HTMLSpanElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
    drag.current = undefined
    setDurationPreview(submission.duration_days)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLSpanElement>, anchor: DurationAnchor) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    event.preventDefault()
    event.stopPropagation()
    const right = event.key === 'ArrowRight'
    const change = anchor === 'start' ? (right ? 1 : -1) : (right ? -1 : 1)
    void saveDuration(Math.max(1, Math.min(365, duration + change)), anchor)
  }

  return (
    <div
      className={[
        'tl-card',
        `status-${status.toLowerCase()}`,
        additional_cost && 'has-extra-charges',
        submission.submission_date < todayIso() && 'is-past',
        selected && 'selected',
        highlight && 'highlight',
      ]
        .filter(Boolean)
        .join(' ')}
      style={{
        ...props.style,
        left:
          (typeof props.style.left === 'number' ? props.style.left : 0) +
          previewDateOffset * props.dayWidth +
          resizeLeftShift,
        width,
      }}
      title={label}
      onContextMenu={(event) => {
        event.preventDefault()
        event.stopPropagation()
        setContextMenu({ x: event.clientX, y: event.clientY })
      }}
      onMouseEnter={showTip}
      onMouseLeave={hideTip}
      onFocus={showTip}
      onBlur={hideTip}
    >
      <button
        type="button"
        className={`tl-card-open${previewDateOffset ? ' is-moving' : ''}`}
        aria-label={label}
        title={`${label}. Drag to move the date; use either edge to change duration.`}
        onPointerDown={(event) => {
          if (event.button !== 0 || saving) return
          event.preventDefault()
          event.stopPropagation()
          event.currentTarget.setPointerCapture(event.pointerId)
          moveDrag.current = { x: event.clientX }
          moveOffset.current = 0
          hideTip()
        }}
        onPointerMove={(event) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId) || !moveDrag.current) return
          event.stopPropagation()
          const offset = Math.round((event.clientX - moveDrag.current.x) / props.dayWidth)
          moveOffset.current = offset
          setPreviewDateOffset(offset)
        }}
        onPointerUp={(event) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
          event.stopPropagation()
          const offset = moveOffset.current
          moveDrag.current = undefined
          if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId)
          }
          if (offset !== 0) {
            suppressClick.current = true
            window.setTimeout(() => { suppressClick.current = false }, 0)
            const date = fromDay(toDay(submission.submission_date) + offset)
            setSaving(true)
            void onMoveDate(submission_id, date).catch(() => {}).finally(() => {
              setPreviewDateOffset(0)
              moveOffset.current = 0
              setSaving(false)
            })
          }
        }}
        onPointerCancel={(event) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
          moveDrag.current = undefined
          moveOffset.current = 0
          setPreviewDateOffset(0)
        }}
        onClick={() => {
          if (suppressClick.current) return
          hideTip()
          onOpen(submission_id)
        }}
      >
        <span className="tl-card-top">
          <i className="tl-status">{status}</i>
          <span className="tl-subject">{subject || `Submission #${versand_nr}`}</span>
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
        onPointerDown={(event) => handlePointerDown(event, 'start')}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
        onKeyDown={(event) => handleKeyDown(event, 'start')}
      />
      <span
        className="tl-resize-left"
        role="slider"
        tabIndex={saving ? -1 : 0}
        aria-label={`Resize start of submission #${versand_nr}`}
        aria-valuemin={1}
        aria-valuemax={365}
        aria-valuenow={duration}
        aria-valuetext={plural(duration, 'day')}
        title={`${durationLabel}; drag or use arrow keys to resize the start`}
        onPointerDown={(event) => handlePointerDown(event, 'end')}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
        onKeyDown={(event) => handleKeyDown(event, 'end')}
      />
      {contextMenu && (
        createPortal(
          <>
            <button
              type="button"
              className="tl-context-dismiss"
              aria-label="Close submission menu"
              onClick={(event) => {
                event.stopPropagation()
                setContextMenu(undefined)
              }}
              onContextMenu={(event) => event.preventDefault()}
            />
          <div
            className="tl-context-menu"
            role="menu"
            style={{ left: contextMenu.x, top: contextMenu.y }}
            onClick={(event) => event.stopPropagation()}
            onContextMenu={(event) => event.preventDefault()}
          >
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setContextMenu(undefined)
                void onDuplicate(submission_id)
              }}
            >
              <Icon name="copy" />
              Duplicate
            </button>
            <button
              type="button"
              role="menuitem"
              className="danger"
              onClick={() => {
                setContextMenu(undefined)
                if (window.confirm(`Delete submission #${versand_nr}? Later submissions will be renumbered.`)) {
                  void onDelete(submission_id)
                }
              }}
            >
              <Icon name="trash" />
              Delete
            </button>
          </div>
          </>,
          document.body,
        )
      )}
    </div>
  )
}
