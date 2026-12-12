import { useMemo, type MouseEvent } from 'react'

import type { Project } from '../../projects'
import type { Submission } from '../../submissions'
import { formatDate, fromDay } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import type { Tip } from './CardTooltip'
import { freeTop, placeCards, ROW_MAX_HEIGHT, ZOOMS, type monthSegments, type Zoom } from './layout'
import { TimelineCard } from './TimelineCard'

export interface HoverDay {
  projectId: string
  day: number
}

interface Props {
  project: Project
  submissions: Submission[]
  zoom: Zoom
  first: number
  count: number
  dayWidth: number
  months: ReturnType<typeof monthSegments>
  selectedId?: number
  highlightId?: number
  hover?: HoverDay
  onHover: (hover: HoverDay | undefined) => void
  onTip: (tip: Tip | undefined) => void
  onOpen: (id: number) => void
  onPickDay: (date: string, projectId: string) => void
}

/** Hàng của một dự án: thẻ tên dính bên trái, các mốc canh giữa theo chiều dọc trên lưới ngày. */
export function TimelineRow(props: Props) {
  const { project, submissions, zoom, first, count, dayWidth, hover, onHover, onTip } = props
  const { cards, height, rowHeight } = useMemo(
    () => placeCards(submissions, first, dayWidth, zoom),
    [submissions, first, dayWidth, zoom],
  )
  const { cardHeight, cardWidth } = ZOOMS[zoom]
  const width = cardWidth(dayWidth)
  const ghostLeft = hover ? (hover.day - first) * dayWidth + (dayWidth - width) / 2 : 0

  /** Ô dưới con trỏ; undefined nếu đang ở trên một mốc. */
  function pointer(event: MouseEvent<HTMLDivElement>): HoverDay | undefined {
    if ((event.target as Element).closest('.tl-card')) return undefined
    const box = event.currentTarget.getBoundingClientRect()
    const day = first + Math.floor((event.clientX - box.left) / dayWidth)
    return { projectId: project.project_id, day }
  }

  return (
    <div
      className="tl-row"
      style={{ minHeight: rowHeight, maxHeight: Math.max(rowHeight, ROW_MAX_HEIGHT) }}
    >
      <div className="tl-label">
        <div className="tl-project">
          <span className="icon-tile">
            <Icon name="folder" />
          </span>
          <strong title={project.project_id}>{project.project_id}</strong>
          <small title={project.project_name ?? undefined}>{project.project_name}</small>
          <p>
            <b>{submissions.length}</b> {submissions.length === 1 ? 'submission' : 'submissions'}
          </p>
        </div>
      </div>
      <div
        className="tl-track"
        style={{ width: count * dayWidth }}
        onMouseMove={(event) => onHover(pointer(event))}
        onMouseLeave={() => onHover(undefined)}
        onClick={(event) => {
          const at = pointer(event)
          if (at) props.onPickDay(fromDay(at.day), project.project_id)
        }}
      >
        {props.months.map((month) => (
          <div key={month.key} className="tl-month-line" style={{ left: month.start * dayWidth }} />
        ))}
        {hover && (
          <div
            className="tl-hover"
            style={{ left: (hover.day - first) * dayWidth, width: dayWidth }}
          />
        )}

        <div className="tl-lanes" style={{ height }}>
          {cards.map(({ submission, left, top, width }) => (
            <TimelineCard
              key={submission.submission_id}
              submission={submission}
              zoom={zoom}
              style={{ left, top, width, height: cardHeight }}
              selected={submission.submission_id === props.selectedId}
              highlight={submission.submission_id === props.highlightId}
              onOpen={props.onOpen}
              onTip={onTip}
            />
          ))}

          {hover && (
            <div
              className="tl-ghost"
              aria-hidden="true"
              style={{
                left: ghostLeft,
                top: freeTop(cards, ghostLeft, width, zoom),
                width,
                height: cardHeight,
              }}
            >
              <Icon name="plus" />
              {zoom !== 'quarter' && <span>{formatDate(fromDay(hover.day)).slice(0, 6)}</span>}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
