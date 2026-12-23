import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type Ref,
  type UIEvent,
} from 'react'
import { useLocation } from 'react-router'

import { toDay } from '../../../shared/lib/dates'
import { ZOOMS, type Zoom } from './layout'

export interface TimelineHandle {
  /** `align`: vị trí của ngày đó trên bề ngang, 0 là mép trái */
  goTo: (date: string, align?: number) => void
  /** -1: về trước, 1: về sau, mỗi lần gần một màn hình */
  page: (direction: -1 | 1) => void
}

interface Options {
  zoom: Zoom
  /** Số ngày của cột đầu tiên */
  first: number
  today: string
  /** Ngày cần cuộn tới ngay khi biết (mở bằng link tới một lần gửi) */
  initialDate?: string
}

/** Cuộn ngang của timeline, tính theo ngày để giữ đúng chỗ khi độ rộng cột thay đổi. */
export function useTimelineScroll(
  ref: Ref<TimelineHandle> | undefined,
  { zoom, first, today, initialDate }: Options,
) {
  const scroller = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  // Cột tên dự án dính ở mép trái, phần còn lại là trục ngày
  const labelWidth = width < 640 ? 132 : 232
  const viewWidth = Math.max(0, width - labelWidth)
  const { days, minDayWidth } = ZOOMS[zoom]
  const dayWidth = Math.max(minDayWidth, Math.floor(viewWidth / days))

  // Bấm lại Timeline trên thanh bên cũng đưa lịch về vị trí mặc định.
  const { key, state } = useLocation()
  const resetKey = state?.resetTimeline ? key : undefined
  const todayDay = toDay(today)
  const defaultLeft = (todayDay - 2 - first) * dayWidth
  /** Ngày ở giữa khi đã cuộn, để trống nếu đang bám theo cột mặc định. */
  const center = useRef<number>(undefined)
  const jumped = useRef(false)
  const shown = useRef({ zoom, days: 0, resetKey })

  useLayoutEffect(() => {
    const element = scroller.current!
    setWidth(element.clientWidth)
    const observer = new ResizeObserver(() => setWidth(element.clientWidth))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  useLayoutEffect(() => {
    if (!viewWidth) return
    const visible = viewWidth / dayWidth

    if (initialDate && !jumped.current) {
      // Mở từ link tới một lần gửi (ngày chỉ biết khi tải xong dữ liệu): để mốc ở bên trái
      // cho ngăn kéo chi tiết không che
      center.current = toDay(initialDate) + visible * 0.25
      jumped.current = true
    } else if (
      (resetKey && resetKey !== shown.current.resetKey) ||
      (shown.current.zoom !== zoom && center.current !== undefined &&
        Math.abs(todayDay - center.current) < shown.current.days / 2)
    ) {
      center.current = undefined
    }
    shown.current = { zoom, days: visible, resetKey }
    scroller.current!.scrollLeft = center.current === undefined
      ? defaultLeft
      : (center.current - first + 0.5) * dayWidth - viewWidth / 2
  }, [viewWidth, dayWidth, first, todayDay, defaultLeft, initialDate, zoom, resetKey])

  useImperativeHandle(
    ref,
    () => ({
      goTo(date, align = 0.5) {
        const element = scroller.current!
        const left = (toDay(date) - first + 0.5) * dayWidth - viewWidth * align
        // Đi quá xa thì nhảy thẳng, cuộn mượt qua nhiều tháng chỉ làm chậm
        const smooth = Math.abs(left - element.scrollLeft) < viewWidth * 3
        element.scrollTo({ left, behavior: smooth ? 'smooth' : 'auto' })
      },
      page(direction) {
        scroller.current!.scrollBy({ left: direction * viewWidth * 0.8, behavior: 'smooth' })
      },
    }),
    [first, dayWidth, viewWidth],
  )

  // Chuột thường chỉ có con lăn dọc: khi không có gì để cuộn dọc thì dùng nó để cuộn ngang
  useEffect(() => {
    const element = scroller.current!
    function onWheel(event: WheelEvent) {
      const vertical = element.scrollHeight > element.clientHeight + 1
      if (vertical || event.ctrlKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return
      event.preventDefault()
      element.scrollLeft += event.deltaY * (event.deltaMode === WheelEvent.DOM_DELTA_LINE ? 32 : 1)
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [])

  function onScroll(event: UIEvent<HTMLDivElement>) {
    const { scrollLeft } = event.currentTarget
    center.current = Math.abs(scrollLeft - defaultLeft) < 1
      ? undefined
      : first - 0.5 + (scrollLeft + viewWidth / 2) / dayWidth
  }

  return { scroller, viewWidth, labelWidth, dayWidth, onScroll }
}
