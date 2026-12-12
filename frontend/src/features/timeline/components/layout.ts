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
  cardWidth: (dayWidth: number) => number
}

export const ZOOMS: Record<Zoom, ZoomConfig> = {
  week: { label: 'Week', days: 7, minDayWidth: 132, cardHeight: 112, cardWidth: (day) => day - 10 },
  // Mốc rộng gần hai ngày để đủ chỗ ghi số bản vẽ và ngày; tâm mốc vẫn nằm đúng cột ngày
  month: { label: 'Month', days: 28, minDayWidth: 42, cardHeight: 90, cardWidth: (day) => day * 2 + 4 },
  // Cột quá hẹp: mốc rộng hơn một ngày, nằm giữa ngày của nó
  quarter: { label: 'Quarter', days: 92, minDayWidth: 11, cardHeight: 48, cardWidth: () => 34 },
}

const CARD_GAP = 6
/** Lề trên và dưới của các mốc trong hàng */
const ROW_PADDING = 14
const ROW_MIN_HEIGHT = 152
/** Hàng được giãn tới mức này để lấp khung khi có ít dự án */
export const ROW_MAX_HEIGHT = 320

export interface Placed {
  submission: Submission
  left: number
  top: number
  width: number
}

/**
 * Xếp các mốc của một dự án: mỗi mốc nằm giữa cột ngày của nó, ở tầng trên cùng còn trống,
 * nên các mốc không bao giờ đè lên nhau dù cùng ngày hay rộng hơn một ngày.
 * `height` là chiều cao của riêng các tầng mốc; `rowHeight` là chiều cao tối thiểu của hàng.
 */
export function placeCards(
  submissions: Submission[],
  firstDay: number,
  dayWidth: number,
  zoom: Zoom,
): { cards: Placed[]; height: number; rowHeight: number } {
  const { cardHeight, cardWidth } = ZOOMS[zoom]
  const width = cardWidth(dayWidth)
  const ends: number[] = []
  const sorted = [...submissions].sort(
    (a, b) => a.submission_date.localeCompare(b.submission_date) || a.versand_nr - b.versand_nr,
  )
  const cards = sorted.map((submission) => {
    const day = toDay(submission.submission_date) - firstDay
    const left = day * dayWidth + (dayWidth - width) / 2
    let lane = ends.findIndex((end) => end <= left)
    if (lane === -1) lane = ends.length
    ends[lane] = left + width + 2
    return { submission, left, width, top: lane * (cardHeight + CARD_GAP) }
  })
  // Luôn chừa thêm một tầng trống dưới cùng, để ô viền đứt có chỗ mà không xô các mốc khi rê chuột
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
