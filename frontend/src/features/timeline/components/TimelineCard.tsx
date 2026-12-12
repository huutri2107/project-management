import type { CSSProperties, SyntheticEvent } from 'react'

import type { Submission } from '../../submissions'
import { CHANNEL, STATUS } from '../../../shared/lib/codes'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import type { Tip } from './CardTooltip'
import type { Zoom } from './layout'

interface Props {
  submission: Submission
  zoom: Zoom
  style: CSSProperties
  selected: boolean
  /** Vừa được tạo: nháy để dễ thấy */
  highlight: boolean
  onOpen: (id: number) => void
  onTip: (tip: Tip | undefined) => void
}

/** Một mốc trên timeline, đánh dấu màu theo status. Cách xếp chữ theo chế độ xem nằm trong timeline.css. */
export function TimelineCard(props: Props) {
  const { submission, zoom, selected, highlight, onOpen, onTip } = props
  const { submission_id, project_id, versand_nr, status, drawing_count, channel } = submission
  const label = `${project_id}, submission #${versand_nr}, ${formatDate(
    submission.submission_date,
  )}, status ${status} ${STATUS[status].label}, ${plural(drawing_count, 'drawing')}`

  const showTip = (event: SyntheticEvent) =>
    onTip({ submission, anchor: event.currentTarget.getBoundingClientRect() })
  const hideTip = () => onTip(undefined)

  return (
    <button
      type="button"
      className={[
        'tl-card',
        `status-${status.toLowerCase()}`,
        selected && 'selected',
        highlight && 'highlight',
      ]
        .filter(Boolean)
        .join(' ')}
      style={props.style}
      aria-label={label}
      onMouseEnter={showTip}
      onMouseLeave={hideTip}
      onFocus={showTip}
      onBlur={hideTip}
      onClick={() => {
        hideTip()
        onOpen(submission_id)
      }}
    >
      <span className="tl-card-top">
        <b>{zoom === 'quarter' ? versand_nr : `#${versand_nr}`}</b>
        <i className="tl-status">{status}</i>
      </span>
      {zoom !== 'quarter' && (
        <>
          <span className="tl-card-count">
            <strong>{drawing_count}</strong> {drawing_count === 1 ? 'drawing' : 'drawings'}
          </span>
          {zoom === 'week' && (
            <small>
              {STATUS[status].label} · {CHANNEL[channel].label}
            </small>
          )}
          <small>{formatDate(submission.submission_date).slice(0, 6)}</small>
        </>
      )}
    </button>
  )
}
