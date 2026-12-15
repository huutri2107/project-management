/** Tính toạ độ cho timeline: khoảng ngày, độ rộng mỗi ngày và xếp tầng các mốc trong một hàng. */

import type { Submission } from '../../submissions'
import { fromDay, monthName, toDay, weekday } from '../../../shared/lib/dates'

export type Zoom = 'week' | 'month' | 'quarter'

interface ZoomConfig {
  label: string
  /** Số ngày vừa một màn hình */
  days: number
  minDayWidth: number
  cardHeight: number
}

export const ZOOMS: Record<Zoom, ZoomConfig> = {
  week: { label: 'Week', days: 7, minDayWidth: 132, cardHeight: 34 },
  month: { label: 'Month', days: 28, minDayWidth: 42, cardHeight: 34 },
  quarter: { label: 'Quarter', days: 92, minDayWidth: 11, cardHeight: 24 },
}

const CARD_GAP = 6
/** Lề trên và dưới của các mốc trong hàng */
const ROW_PADDING = 14
const ROW_MIN_HEIGHT = 76
/** Hàng được giãn tới mức này để lấp khung khi có ít dự án */
export const ROW_MAX_HEIGHT = 320

export interface Placed {
  submission: Submission
  left: number
  top: number
  width: number
}

/**
 * Xếp các thanh của một dự án: ngày trong dữ liệu là ngày kết thúc; thanh lùi về theo thời lượng,
 * nên các thanh không bao giờ đè lên nhau dù cùng ngày hay dài nhiều ngày.
 * `height` là chiều cao của riêng các tầng thanh; `rowHeight` là chiều cao tối thiểu của hàng.
 */
export function placeCards(
  submissions: Submission[],
  firstDay: number,
  dayWidth: number,
  zoom: Zoom,
): { cards: Placed[]; height: number; rowHeight: number } {
  const { cardHeight } = ZOOMS[zoom]
  const ends: number[] = []
  const startDay = (submission: Submission) =>
    toDay(submission.submission_date) - submission.duration_days + 1
  const sorted = [...submissions].sort(
    (a, b) => startDay(a) - startDay(b) || a.versand_nr - b.versand_nr,
  )
  const cards = sorted.map((submission) => {
    const day = startDay(submission) - firstDay
    const left = day * dayWidth + 2
    const width = Math.max(8, submission.duration_days * dayWidth - 4)
    // Reserve enough room for the whole subject label while preserving the bar's date-based width.
    const subject = submission.subject || `Submission #${submission.versand_nr}`
    const labelWidth = subject.length * (zoom === 'quarter' ? 4.8 : 6.2) + 42
    const occupiedWidth = Math.max(width, labelWidth)
    let lane = ends.findIndex((end) => end <= left)
    if (lane === -1) lane = ends.length
    ends[lane] = left + occupiedWidth + 2
    return { submission, left, width, top: lane * (cardHeight + CARD_GAP) }
  })
  // Luôn chừa thêm một tầng trống dưới cùng để thanh tạo mới không xô các thanh hiện có
  const height = (ends.length + 1) * (cardHeight + CARD_GAP) - CARD_GAP
  return { cards, height, rowHeight: Math.max(ROW_MIN_HEIGHT, height + 2 * ROW_PADDING) }
}

/** Tầng trên cùng còn trống cho một mốc mới đặt tại `left`: chỗ để vẽ ô viền đứt. */
export function freeTop(cards: Placed[], left: number, width: number, zoom: Zoom): number {
  const step = ZOOMS[zoom].cardHeight + CARD_GAP
  const taken = (top: number) =>
    cards.some((c) => c.top === top && c.left < left + width + 2 && left < c.left + c.width + 2)
  let top = 0
  while (taken(top)) top += step
  return top
}

/** Khoảng ngày cuộn được: bao mọi lần gửi và hôm nay, chừa lề hai đầu, bắt đầu từ Thứ Hai. */
export function dayRange(dates: string[], today: string): { first: number; count: number } {
  const days = [...dates, today].map(toDay)
  // Lề trái đủ rộng để hôm nay nằm đúng chỗ ở chế độ quý ngay cả khi chưa có lần gửi nào
  let first = days.reduce((a, b) => Math.min(a, b)) - 75
  first -= weekday(first)
  const last = days.reduce((a, b) => Math.max(a, b)) + 120
  return { first, count: last - first + 1 }
}

export function monthSegments(first: number, count: number) {
  const end = first + count
  const segments: { key: string; label: string; start: number; length: number }[] = []
  for (let day = first; day < end; ) {
    const date = fromDay(day)
    const [year, month] = date.split('-').map(Number) as [number, number]
    const next = toDay(month === 12 ? `${year + 1}-01-01` : `${year}-${month + 1}-01`)
    segments.push({
      key: date.slice(0, 7),
      label: monthName(date),
      start: day - first,
      length: Math.min(next, end) - day,
    })
    day = next
  }
  return segments
}
