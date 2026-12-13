import type { Submission } from '../../submissions'
import { CHANNEL, FORMAT } from '../../../shared/lib/codes'
import { formatDate, weekdayName } from '../../../shared/lib/dates'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { plural } from '../../../shared/lib/text'

export interface Tip {
  submission: Submission
  /** Vị trí của mốc trên màn hình */
  anchor: DOMRect
}

const WIDTH = 272

/** Thẻ thông tin nhanh khi rê chuột hoặc focus vào một mốc. */
export function CardTooltip({ tip }: { tip: Tip }) {
  const { submission, anchor } = tip
  const { project_id, versand_nr, submission_date, duration_days, status, format, channel, drawing_count } =
    submission
  const center = anchor.left + anchor.width / 2
  return (
    <div
      className="tl-tip"
      role="tooltip"
      style={{
        width: WIDTH,
        left: Math.max(8, Math.min(center - WIDTH / 2, window.innerWidth - WIDTH - 8)),
        top: anchor.bottom + 8,
      }}
    >
      <p className="tl-tip-project">
        {project_id}
      </p>
      <p>
        <strong>Submission #{versand_nr}</strong> · {plural(drawing_count, 'drawing')}
      </p>
      <p>
        {weekdayName(submission_date)}, {formatDate(submission_date)}
      </p>
      <p>{duration_days} {duration_days === 1 ? 'day' : 'days'} planned</p>
      <p>
        <StatusBadge status={status} withLabel />
        <span>
          {format} {FORMAT[format].label} · {channel} {CHANNEL[channel].label}
        </span>
      </p>
    </div>
  )
}
