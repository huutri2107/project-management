import { formatDate, fromDay, weekday, weekdayShort } from '../../../shared/lib/dates'
import { monthSegments, type Zoom } from './layout'

interface Props {
  zoom: Zoom
  first: number
  count: number
  dayWidth: number
  todayDay: number
  hoverDay?: number
  onPickDay?: (date: string) => void
}

/** Trục thời gian: hàng tháng và hàng ngày, dính ở mép trên khi cuộn. */
export function TimelineHeader(props: Props) {
  const { zoom, first, count, dayWidth, todayDay, hoverDay, onPickDay } = props
  // Chế độ quý quá chật: mỗi ô là một tuần, chỉ ghi số của ngày Thứ Hai
  const span = zoom === 'quarter' ? 7 : 1

  const days = []
  for (let offset = 0; offset < count; offset += span) {
    const day = first + offset
    const inWeek = weekday(day)
    const date = fromDay(day)
    days.push(
      <button
        type="button"
        key={offset}
        tabIndex={-1}
        className={[
          'tl-day',
          span === 1 && inWeek > 4 && 'weekend',
          span === 1 && day === todayDay && 'today',
          hoverDay !== undefined && hoverDay >= day && hoverDay < day + span && 'hovered',
        ]
          .filter(Boolean)
          .join(' ')}
        style={{ left: offset * dayWidth, width: span * dayWidth }}
        title={onPickDay && `New submission on ${formatDate(date)}`}
        onClick={() => onPickDay?.(date)}
      >
        {span === 1 && <span>{weekdayShort(day)}</span>}
        <b>{Number(date.slice(8))}</b>
      </button>,
    )
  }

  return (
    <div className="tl-header">
      <div className="tl-label">Project</div>
      <div style={{ width: count * dayWidth }}>
        <div className="tl-months">
          {monthSegments(first, count).map((month) => (
            <div
              key={month.key}
              className="tl-month"
              style={{ left: month.start * dayWidth, width: month.length * dayWidth }}
            >
              <span>{month.label}</span>
            </div>
          ))}
        </div>
        <div className="tl-days">{days}</div>
      </div>
    </div>
  )
}
