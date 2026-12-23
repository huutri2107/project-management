import type { Submission } from '../../submissions'
import { TeamLabel } from './TeamLabel'
import { displaySubject } from '../../submissions/subjectTypes'
import { StatusBadge } from '../../../shared/components/StatusBadge'

export interface Tip {
  submission: Submission
  /** Vị trí của mốc trên màn hình */
  anchor: DOMRect
}

const WIDTH = 272

/** Thẻ thông tin nhanh khi rê chuột hoặc focus vào một mốc. */
export function CardTooltip({ tip }: { tip: Tip }) {
  const { submission, anchor } = tip
  const { team_name, subject, status } = submission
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
      {subject && <p className="tl-tip-subject">{displaySubject(subject)}</p>}
      <p className="tl-tip-team">
        {team_name ? <TeamLabel submission={submission} /> : 'No team'}
      </p>
      <p><StatusBadge status={status} withLabel /></p>
    </div>
  )
}
