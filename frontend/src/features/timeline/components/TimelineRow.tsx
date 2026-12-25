import { memo, useLayoutEffect, useMemo } from 'react'
import type { GroupRows } from './useTimelineSelection'

import { MonthlyPlanlisteExport, type Project } from '../../projects'
import type { Submission } from '../../submissions'
import type { DurationAnchor } from '../../submissions/api/submissions'
import type { Tip } from './CardTooltip'
import { placeCards, ROW_MAX_HEIGHT, ZOOMS, type monthSegments, type Zoom } from './layout'
import type { OpenTimelineMenu } from './TimelineMenu'
import { TimelineCard } from './TimelineCard'
import { useTimelinePositions } from './useTimelinePositions'

interface Props {
  project: Project
  submissions: Submission[]
  hiddenIds: ReadonlySet<number>
  selection: ReadonlySet<number>
  groupRows: GroupRows
  zoom: Zoom
  first: number
  count: number
  dayWidth: number
  months: ReturnType<typeof monthSegments>
  selectedId?: number
  highlightId?: number
  onTip: (tip: Tip | undefined) => void
  onOpen: (id: number) => void
  onResizeDuration: (id: number, durationDays: number, anchor: DurationAnchor) => Promise<void>
  onMoveDate: (id: number, submissionDate: string, restorePositions: () => void) => Promise<void>
  remember: (undo: () => void, submission?: Submission) => void
  onMenu: OpenTimelineMenu
}

/** Hàng của một dự án: tên dính bên trái, các thanh thời lượng xếp tầng trên lưới ngày. */
export const TimelineRow = memo(function TimelineRow(props: Props) {
  const { project, submissions, zoom, first, count, dayWidth, onTip } = props
  const { cards, height, rowHeight, teamSpace } = useMemo(
    () => placeCards(submissions, first, dayWidth, zoom),
    [submissions, first, dayWidth, zoom],
  )
  // Xếp tầng trước khi ẩn để giữ nguyên vị trí các thanh và chiều cao từng hàng.
  const { track, placed, saveTop, bounds, moveGroup, restorePositions } = useTimelinePositions(project.project_id, cards, height, zoom, teamSpace)
  useLayoutEffect(() => {
    const rows = props.groupRows.current
    rows.set(project.project_id, moveGroup)
    return () => { rows.delete(project.project_id) }
  }, [props.groupRows, project.project_id, moveGroup])
  const visibleCards = useMemo(
    () => placed.filter(({ submission }) => !props.hiddenIds.has(submission.submission_id)),
    [placed, props.hiddenIds],
  )
  const { cardHeight } = ZOOMS[zoom]
  // A manual move can put two long labels on the same line.
  const labelWidths = useMemo(() => visibleCards.map((card, index) => {
    for (let i = index + 1; i < visibleCards.length; i++) {
      const next = visibleCards[i]
      if (Math.abs(next.top - card.top) < bounds.laneHeight) return next.left - card.left - 3
    }
    return undefined
  }), [visibleCards, bounds.laneHeight])

  return (
    <div
      className="tl-row"
      style={{ minHeight: rowHeight, maxHeight: Math.max(rowHeight, ROW_MAX_HEIGHT) }}
    >
      <div className="tl-label">
        <div className="tl-project">
          <div className="tl-project-identity">
            <strong title={project.project_id}>{project.project_id}</strong>
            {project.project_name && project.project_name !== project.project_id && (
              <small title={project.project_name}>{project.project_name}</small>
            )}
          </div>
          <MonthlyPlanlisteExport projectId={project.project_id} />
        </div>
      </div>
      <div
        ref={track}
        className="tl-track"
        style={{ width: count * dayWidth }}
        data-project-id={project.project_id}
      >
        {props.months.map((month) => (
          <div key={month.key} className="tl-month-line" style={{ left: month.start * dayWidth }} />
        ))}
        <div className="tl-lanes" style={{ height }}>
          {visibleCards.map((card, index) => (
            <TimelineCard
              key={card.submission.submission_id}
              submission={card.submission}
              left={card.left}
              top={card.top}
              height={cardHeight}
              bounds={bounds}
              labelWidth={labelWidths[index]}
              onMoveTop={(id, top, movedDate) => {
                if (!movedDate) props.remember(restorePositions, card.submission)
                saveTop(id, top)
              }}
              selected={card.submission.submission_id === props.selectedId ||
                (props.selection.size === 1 && props.selection.has(card.submission.submission_id))}
              inGroup={props.selection.size > 1 && props.selection.has(card.submission.submission_id)}
              highlight={card.submission.submission_id === props.highlightId}
              dayWidth={dayWidth}
              onOpen={props.onOpen}
              onResizeDuration={props.onResizeDuration}
              onMoveDate={(id, date) => props.onMoveDate(id, date, restorePositions)}
              onMenu={props.onMenu}
              onTip={onTip}
            />
          ))}
        </div>
      </div>
    </div>
  )
})
