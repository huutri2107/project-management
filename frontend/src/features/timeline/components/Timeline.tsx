import {
  useCallback,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
  type Ref,
} from 'react'
import { Link } from 'react-router'

import type { Project } from '../../projects'
import type { Submission } from '../../submissions'
import { SUBJECT_TYPES } from '../../submissions/subjectTypes'
import type { DurationAnchor } from '../../submissions/api/submissions'
import { fromDay, toDay } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import { CardTooltip, type Tip } from './CardTooltip'
import { ExtraChargesIcon } from './ExtraChargesIcon'
import { dayRange, monthSegments, type Zoom } from './layout'
import { TimelineMenu, type MenuTarget, type OpenTimelineMenu } from './TimelineMenu'
import type { TimelineVisibility } from './useTimelineVisibility'
import { TimelineHeader } from './TimelineHeader'
import { TimelineRow } from './TimelineRow'
import { useTimelineSelection, type MoveGroup } from './useTimelineSelection'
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
  visibility: TimelineVisibility
  initialDate?: string
  selectedId?: number
  highlightId?: number
  /** Đang tải, lỗi, chưa có dữ liệu: nằm đè lên lưới ngày */
  notice?: ReactNode
  onOpen: (id: number) => void
  onMoveGroup: MoveGroup
  onResizeDuration: (id: number, durationDays: number, anchor: DurationAnchor) => Promise<void>
  onMoveDate: (id: number, submissionDate: string, restorePositions: () => void) => Promise<void>
  remember: (undo: () => void, submission?: Submission) => void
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
  const [tip, setTip] = useState<Tip>()
  const todayDay = toDay(today)
  const [menu, setMenu] = useState<MenuTarget>()
  const group = useTimelineSelection(submissions, props.visibility.hidden, dayWidth, props.onMoveGroup)
  const pan = useRef<{ pointerId: number; x: number; scrollLeft: number } | undefined>(undefined)

  function startPan(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 1 || (event.target as Element).closest('.tl-label')) return
    event.preventDefault()
    const element = event.currentTarget
    pan.current = { pointerId: event.pointerId, x: event.clientX, scrollLeft: element.scrollLeft }
    element.setPointerCapture(event.pointerId)
    element.classList.add('is-panning')
  }

  function movePan(event: PointerEvent<HTMLDivElement>) {
    const active = pan.current
    if (!active || active.pointerId !== event.pointerId) return
    event.preventDefault()
    event.currentTarget.scrollLeft = active.scrollLeft + active.x - event.clientX
  }

  function stopPan(event: PointerEvent<HTMLDivElement>) {
    if (pan.current?.pointerId !== event.pointerId) return
    pan.current = undefined
    event.currentTarget.classList.remove('is-panning')
  }

  const openMenu = useCallback<OpenTimelineMenu>((event, submission) => {
    event.preventDefault()
    event.stopPropagation()
    setTip(undefined)
    setMenu({ x: event.clientX, y: event.clientY, submission })
  }, [])

  return (
    <section className={`tl panel zoom-${zoom}`}>
      <div className="tl-view">
        <div
          ref={scroller}
          className="tl-scroll"
          onPointerDownCapture={event => {
            if (group.start(event)) setTip(undefined)
          }}
          onPointerDown={startPan}
          onPointerMove={movePan}
          onPointerUp={stopPan}
          onPointerCancel={stopPan}
          onLostPointerCapture={stopPan}
          onContextMenu={(event) => {
            const track = (event.target as Element).closest<HTMLElement>('.tl-track, .tl-days')
            if (!track || !onPickDay) return
            event.preventDefault()
            const column = Math.floor((event.clientX - track.getBoundingClientRect().left) / dayWidth)
            if (column < 0 || column >= count) return
            const date = fromDay(first + column)
            const projectId = track.dataset.projectId
            setTip(undefined)
            setMenu({
              x: event.clientX,
              y: event.clientY,
              onNew: () => onPickDay(date, projectId),
            })
          }}
          tabIndex={0}
          aria-label="Submission timeline, scrolls horizontally by date"
          onScroll={(event) => {
            onScroll(event)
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
              />
              {group.box && <div className="tl-marquee" style={group.box} />}
              {projects.map((project) => (
                <TimelineRow
                  key={project.project_id}
                  project={project}
                  submissions={byProject.get(project.project_id) ?? []}
                  hiddenIds={props.visibility.hidden}
                  selection={group.selection}
                  groupRows={group.rows}
                  zoom={zoom}
                  first={first}
                  count={count}
                  dayWidth={dayWidth}
                  months={months}
                  selectedId={props.selectedId}
                  highlightId={props.highlightId}
                  onTip={setTip}
                  onOpen={props.onOpen}
                  onResizeDuration={props.onResizeDuration}
                  onMoveDate={props.onMoveDate}
                  remember={props.remember}
                  onMenu={openMenu}
                />
              ))}
              <div className="tl-row tl-fill">
                <div className="tl-label">
                  {projects.length > 0 && (
                    <Link className="add-tile" to="/project-management/nap-file">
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
          <>
            <span className="past">Past</span>
            <span>Submission</span>
              {SUBJECT_TYPES.map(type => (
                <span key={type.id} data-subject-kind={type.id}>{type.label}</span>
              ))}
              <span className="extra"><ExtraChargesIcon />Extra charges</span>
            <p aria-live="polite">{group.hint || 'Drag on empty space to select · Middle-drag to pan · Right-click to create · Ctrl+Z to undo'}</p>
          </>
        )}
      </footer>
      {tip && !menu && !group.hint && <CardTooltip tip={tip} />}
      {menu && (
        <TimelineMenu
          target={menu}
          visibility={props.visibility}
          onClose={() => setMenu(undefined)}
          onDuplicate={props.onDuplicate}
          onDelete={props.onDelete}
        />
      )}
    </section>
  )
}
