import { useMemo, useState, type CSSProperties, type ReactNode, type Ref } from 'react'
import { Link } from 'react-router'

import type { Project } from '../../projects'
import type { Submission } from '../../submissions'
import type { DurationAnchor } from '../../submissions/api/submissions'
import { toDay } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import { CardTooltip, type Tip } from './CardTooltip'
import { dayRange, monthSegments, type Zoom } from './layout'
import { TimelineHeader } from './TimelineHeader'
import { TimelineRow, type HoverDay } from './TimelineRow'
import { useTimelineScroll, type TimelineHandle } from './useTimelineScroll'

interface Props {
  ref?: Ref<TimelineHandle>
  zoom: Zoom
  today: string
  /** Ngày của mọi lần gửi (cả những lần đang bị lọc), để khoảng cuộn không đổi khi lọc */
  dates: string[]
  /** Mỗi dự án đang xem là một hàng */
  projects: Project[]
  submissions: Submission[]
  initialDate?: string
  selectedId?: number
  highlightId?: number
  /** Đang tải, lỗi, chưa có dữ liệu: nằm đè lên lưới ngày */
  notice?: ReactNode
  onOpen: (id: number) => void
  onResizeDuration: (id: number, durationDays: number, anchor: DurationAnchor) => Promise<void>
  onMoveDate: (id: number, submissionDate: string) => Promise<void>
  onDuplicate: (id: number) => Promise<void>
  onDelete: (id: number) => Promise<void>
  /** Không truyền khi chưa thể tạo lần gửi (chưa có dự án) */
  onPickDay?: (date: string, projectId?: string) => void
}

/** Trục ngày nằm ngang, mỗi dự án một hàng, mỗi lần gửi là một thanh bắt đầu đúng ngày. */
export function Timeline(props: Props) {
  const { zoom, today, dates, projects, submissions, notice, onPickDay } = props
  const { first, count } = useMemo(() => dayRange(dates, today), [dates, today])
  const { scroller, viewWidth, labelWidth, dayWidth, onScroll } = useTimelineScroll(props.ref, {
    zoom,
    first,
    today,
    initialDate: props.initialDate,
  })
  const byProject = useMemo(() => Map.groupBy(submissions, (s) => s.project_id), [submissions])
  const months = useMemo(() => monthSegments(first, count).slice(1), [first, count])
  /** Ô dưới con trỏ, để vẽ mốc mờ "tạo lần gửi" */
  const [hover, setHover] = useState<HoverDay>()
  const [tip, setTip] = useState<Tip>()
  const todayDay = toDay(today)

  return (
    <section className={`tl panel zoom-${zoom}`}>
      <div className="tl-view">
        <div
          ref={scroller}
          className="tl-scroll"
          tabIndex={0}
          aria-label="Submission timeline, scrolls horizontally by date"
          onScroll={(event) => {
            onScroll(event)
            setHover(undefined)
            setTip(undefined)
          }}
        >
          {viewWidth > 0 && (
            <div
              className="tl-canvas"
              style={
                {
                  width: labelWidth + count * dayWidth,
                  '--tl-label': `${labelWidth}px`,
                  '--tl-day': `${dayWidth}px`,
                } as CSSProperties
              }
            >
              <TimelineHeader
                zoom={zoom}
                first={first}
                count={count}
                dayWidth={dayWidth}
                todayDay={todayDay}
                hoverDay={hover?.day}
                onPickDay={onPickDay}
              />
              {projects.map((project) => (
                <TimelineRow
                  key={project.project_id}
                  project={project}
                  submissions={byProject.get(project.project_id) ?? []}
                  zoom={zoom}
                  first={first}
                  count={count}
                  dayWidth={dayWidth}
                  months={months}
                  selectedId={props.selectedId}
                  highlightId={props.highlightId}
                  hover={hover?.projectId === project.project_id ? hover : undefined}
                  onHover={setHover}
                  onTip={setTip}
                  onOpen={props.onOpen}
                  onResizeDuration={props.onResizeDuration}
                  onMoveDate={props.onMoveDate}
                  onDuplicate={props.onDuplicate}
                  onDelete={props.onDelete}
                  onPickDay={(date, projectId) => onPickDay?.(date, projectId)}
                />
              ))}
              <div className="tl-row tl-fill">
                <div className="tl-label">
                  {projects.length > 0 && (
                    <Link className="add-tile" to="/du-an/nap-file">
                      <Icon name="plus" />
                      Add project
                    </Link>
                  )}
                </div>
                <div className="tl-track" aria-hidden="true" style={{ width: count * dayWidth }}>
                  {months.map((month) => (
                    <div
                      key={month.key}
                      className="tl-month-line"
                      style={{ left: month.start * dayWidth }}
                    />
                  ))}
                </div>
              </div>
              <div
                className="tl-today"
                style={{ left: labelWidth + (todayDay - first + 0.5) * dayWidth }}
              />
            </div>
          )}
        </div>
        {notice && <div className="tl-notice">{notice}</div>}
      </div>

      <footer className="tl-legend">
        {projects.length > 0 && (
          <p>
            Drag a bar to move it; drag either edge to change its duration. Click an empty cell to create a submission.
          </p>
        )}
      </footer>
      {tip && <CardTooltip tip={tip} />}
    </section>
  )
}
