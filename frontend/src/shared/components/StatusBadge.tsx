import { describeCode, STATUS, type Status } from '../lib/codes'

/** Status của lần gửi: V, P hoặc F, mỗi loại một màu. `withLabel` kèm nghĩa. */
export function StatusBadge({ status, withLabel }: { status: Status; withLabel?: boolean }) {
  return (
    <span
      className={`status-badge status-${status.toLowerCase()}`}
      title={describeCode(status, STATUS[status])}
    >
      <b>{status}</b>
      {withLabel && STATUS[status].label}
    </span>
  )
}
