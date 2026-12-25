import {
  useLayoutEffect,
  useState,
  type KeyboardEvent,
  type SyntheticEvent,
} from 'react'
import { useTimelineDrag } from './useTimelineDrag'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import type { OpenTimelineMenu } from './TimelineMenu'

import type { Submission } from '../../submissions'
import { STATUS } from '../../../shared/lib/codes'
import { Icon } from '../../../shared/components/Icon'
import { formatDate, fromDay, toDay } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import type { Tip } from './CardTooltip'
import { TeamLabel } from './TeamLabel'
import { ExtraChargesIcon } from './ExtraChargesIcon'
import { displaySubject, subjectType } from '../../submissions/subjectTypes'
import type { DurationAnchor } from '../../submissions/api/submissions'

interface Props {
  submission: Submission
  left: number
  top: number
  height: number
  bounds: { min: number; max: number }
  onMoveTop: (id: number, top: number, movedDate: boolean) => void
  labelWidth?: number
  dayWidth: number
  selected: boolean
  inGroup: boolean
  /** Vừa được tạo: nháy để dễ thấy */
  highlight: boolean
  onOpen: (id: number) => void
  onResizeDuration: (id: number, durationDays: number, anchor: DurationAnchor) => Promise<void>
  onMoveDate: (id: number, submissionDate: string) => Promise<void>
  onMenu: OpenTimelineMenu
  onTip: (tip: Tip | undefined) => void
}

/** Kéo ngang để dời ngày, kéo dọc để sắp xếp trong dự án, kéo hai đầu để đổi thời lượng. */
export function TimelineCard(props: Props) {
  const { submission, selected, highlight, onOpen, onResizeDuration, onMoveDate, onTip } = props
  const { submission_id, project_id, versand_nr, status, drawing_count, additional_cost } = submission
  const subject = displaySubject(submission.subject)
  // Keep the whole displayed interval until the refreshed list catches up, including
  // when another drag starts immediately after resizing the right edge.
  const [pending, setPending] = useState<{ date: string; duration: number; offset?: number }>()
  const [saving, setSaving] = useState(false)
  const displayedDate = pending?.date ?? submission.submission_date
  const lock = useSubmissionLock()
  const isPast = lock.isPast({ submission_id, submission_date: displayedDate })
  const locked = lock.enabled && isPast
  const duration = pending?.duration ?? submission.duration_days
  // Hold the drop position relative to the project, even if the new date changes the lane count.
  const top = pending?.offset === undefined
    ? props.top
    : Math.min(props.bounds.max, props.bounds.min + pending.offset)
  const width = Math.max(8, duration * props.dayWidth - 4)
  const startShift = pending
    ? toDay(displayedDate) - toDay(submission.submission_date) + submission.duration_days - duration
    : 0
  const durationLabel = plural(duration, 'day')
  const label = `${project_id}, submission #${versand_nr}${subject ? `, ${subject}` : ''}, ${formatDate(
    displayedDate,
  )}, ${durationLabel}, status ${status} ${STATUS[status].label}, ${plural(drawing_count, 'drawing')}` +
    (additional_cost ? ', Extra charges' : '') + (submission.team_name ? `, ${submission.team_name}` : '')

  useLayoutEffect(() => {
    if (pending?.date !== submission.submission_date || pending.duration !== submission.duration_days) return
    // Resolve collisions against the destination date, before painting the refreshed row.
    if (pending.offset !== undefined) props.onMoveTop(submission_id, top, true)
    setPending(undefined)
  }, [pending, submission.submission_date, submission.duration_days, props.onMoveTop, submission_id, top])

  const showTip = (event: SyntheticEvent) => {
    if (moveDrag.current) return
    onTip({
      submission: { ...submission, submission_date: displayedDate, duration_days: duration },
      anchor: event.currentTarget.getBoundingClientRect(),
    })
  }
  const hideTip = () => onTip(undefined)

  async function saveDuration(days: number, anchor: DurationAnchor) {
    if (locked || days === duration || saving) return
    const date = anchor === 'start' ? fromDay(toDay(displayedDate) + days - duration) : displayedDate
    setPending({ date, duration: days, offset: pending?.offset })
    setSaving(true)
    try {
      await onResizeDuration(submission_id, days, anchor)
    } catch {
      setPending(pending)
    } finally {
      setSaving(false)
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLSpanElement>, anchor: DurationAnchor) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
    event.preventDefault()
    event.stopPropagation()
    const right = event.key === 'ArrowRight'
    const change = anchor === 'start' ? (right ? 1 : -1) : (right ? -1 : 1)
    void saveDuration(Math.max(1, Math.min(365, duration + change)), anchor)
  }

  const { card, bind, drag: moveDrag, suppressClick } = useTimelineDrag({
    dayWidth: props.dayWidth,
    date: displayedDate,
    locked,
    duration,
    top,
    bounds: props.bounds,
    saving,
    onStart: hideTip,
    onResize: saveDuration,
    onDrop(date, droppedTop) {
      const offset = droppedTop - props.bounds.min
      if (date === displayedDate) {
        if (pending) setPending({ ...pending, offset })
        else props.onMoveTop(submission_id, droppedTop, false)
        return
      }
      setPending({ date, duration, offset })
      setSaving(true)
      void onMoveDate(submission_id, date)
        .catch(() => setPending(pending))
        .finally(() => setSaving(false))
    },
  })

  return (
    <div
      ref={card}
      data-submission-id={submission_id}
      data-min-shift={props.bounds.min - top}
      data-max-shift={props.bounds.max - top}
      data-busy={saving || pending ? 'true' : undefined}
      data-subject-kind={subjectType(subject)?.id}
      className={[
        'tl-card',
        `status-${status.toLowerCase()}`,
        isPast && 'is-past',
        locked && 'is-locked',
        selected && 'selected',
        props.inGroup && 'in-group',
        highlight && 'highlight',
        top - props.bounds.min < 34 && 'label-below',
      ]
        .filter(Boolean)
        .join(' ')}
      style={{
        left: props.left + startShift * props.dayWidth,
        top,
        height: props.height,
        width: `var(--drag-width, ${width}px)`,
      }}
      title={label}
      onContextMenu={(event) => props.onMenu(event, submission)}
      onMouseEnter={showTip}
      onMouseLeave={hideTip}
      onFocus={showTip}
      onBlur={hideTip}
    >
      <button
        type="button"
        className="tl-card-open"
        style={{ maxWidth: props.labelWidth }}
        aria-label={label}
        title={locked
          ? `${label}. Locked. Click to view or export.`
          : `${label}. Drag up or down to arrange within this project. Drag horizontally to change the date.`}
        {...bind('move')}
        onClick={(event) => {
          if (event.detail && suppressClick.current) return
          hideTip()
          onOpen(submission_id)
        }}
      >
        {(submission.team_name || additional_cost) && (
          <span className="tl-card-team" aria-hidden="true" style={{ maxWidth: Math.min(260, props.labelWidth ?? 260) }}>
            {additional_cost && <ExtraChargesIcon />}
            {submission.team_name && (
              <>
                <Icon name="users" />
                <TeamLabel submission={submission} />
              </>
            )}
          </span>
        )}
        <span className="tl-card-top">
          <i className="tl-status">{status}</i>
          <span className="tl-subject">{subject || `Submission #${versand_nr}`}</span>
        </span>
      </button>
      {!locked && !props.inGroup && (['start', 'end'] as const).map((anchor) => (
        <span
          key={anchor}
          className={anchor === 'start' ? 'tl-resize' : 'tl-resize-left'}
          role="slider"
          tabIndex={saving ? -1 : 0}
          aria-label={`Resize ${anchor === 'start' ? 'end' : 'start'} of submission #${versand_nr}`}
          aria-valuemin={1}
          aria-valuemax={365}
          aria-valuenow={duration}
          aria-valuetext={durationLabel}
          title={`${durationLabel}; drag or use arrow keys to resize`}
          {...bind(anchor)}
          onKeyDown={(event) => handleKeyDown(event, anchor)}
        />
      ))}
    </div>
  )
}
