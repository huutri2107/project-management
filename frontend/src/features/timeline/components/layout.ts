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
): { cards: Placed[]; height: number; rowHeight: number; teamSpace: number } {
  const { cardHeight } = ZOOMS[zoom]
  const teamSpace = submissions.some(s => s.team_name || s.additional_cost) ? 18 : 0
  const step = cardHeight + teamSpace + CARD_GAP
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
    const coinSpace = submission.additional_cost ? 13 + 4 : 0 // Coin width and flex gap
    const teamWidth = submission.team_name
      ? Math.min(260, submission.team_name.length * 7 + 24 + coinSpace)
      : coinSpace
    const occupiedWidth = Math.max(width, labelWidth, teamWidth)
    let lane = ends.findIndex((end) => end <= left)
    if (lane === -1) lane = ends.length
    ends[lane] = left + occupiedWidth + 2
    // Only the collision box grows. The visible bar still spans its actual dates.
    return { submission, left, width: teamSpace ? occupiedWidth : width, top: teamSpace + lane * step }
  })
  // Reserve one spare lane for rearranging bars within the project.
  const height = (ends.length + 1) * step - CARD_GAP
  return { cards, height, rowHeight: Math.max(ROW_MIN_HEIGHT, height + 2 * ROW_PADDING), teamSpace }
}

type Bounds = { min: number; max: number; laneHeight: number }

function overlaps(a: Placed, b: Placed) {
  return a.left < b.left + b.width + 2 && b.left < a.left + a.width + 2
}

function freeTop(cards: Placed[], card: Placed, { min, max, laneHeight }: Bounds) {
  const step = laneHeight + CARD_GAP
  const desired = card.top
  const neighbors = cards.filter((c) => overlaps(c, card)).sort((a, b) => a.top - b.top)
  let closest: number | undefined
  let start = min
  function consider(end: number) {
    if (start > end + 0.001) return
    const top = Math.min(end, Math.max(start, desired))
    if (closest === undefined || Math.abs(top - desired) < Math.abs(closest - desired)) {
      closest = top
    }
  }
  for (const other of neighbors) {
    consider(Math.min(max, other.top - step))
    start = Math.max(start, other.top + step)
  }
  consider(max)
  return closest
}

/** Keep the dropped bar fixed. Only bars that intersect it need a new slot. */
export function arrangeTops(cards: Placed[], bounds: Bounds, movedId?: number): Placed[] {
  // Cards arrive sorted by start day. Handle independent date ranges separately.
  const result: Placed[] = []
  for (let start = 0; start < cards.length;) {
    let end = start + 1
    let right = cards[start].left + cards[start].width + 2
    while (end < cards.length && cards[end].left < right) {
      right = Math.max(right, cards[end].left + cards[end].width + 2)
      end++
    }
    result.push(...arrangeGroup(cards.slice(start, end), bounds, movedId))
    start = end
  }
  return result
}

function arrangeGroup(cards: Placed[], bounds: Bounds, movedId?: number): Placed[] {
  const moved = cards.find((c) => c.submission.submission_id === movedId)
  const fixed: Placed[] = moved ? [moved] : []
  const displaced: Placed[] = []
  const step = bounds.laneHeight + 2
  for (const card of cards) {
    if (card === moved) continue
    const blocked = fixed.some((c) => overlaps(c, card) && Math.abs(c.top - card.top) < step - 0.001)
    if (blocked) displaced.push(card)
    else fixed.push(card)
  }
  if (!displaced.length) return cards

  const replacements = new Map<Placed, number>()
  for (const card of displaced) {
    const top = freeTop(fixed, card, bounds)
    if (top === undefined) return packAround(cards, moved ?? fixed[0], bounds)
    replacements.set(card, top)
    fixed.push({ ...card, top })
  }
  return cards.map((card) => replacements.has(card) ? { ...card, top: replacements.get(card)! } : card)
}

// Fragmented gaps can leave no full slot. Keep the anchor and pack the overlapping
// date range in start-date order. The spare lane and row padding allow a 2px gap.
function packAround(cards: Placed[], anchor: Placed, bounds: Bounds): Placed[] {
  const step = bounds.laneHeight + 2
  const slots: number[] = []
  for (let y = bounds.min; y <= anchor.top - step; y += step) slots.push(y)
  for (let y = bounds.max; y >= anchor.top + step; y -= step) slots.push(y)
  const ends = slots.map(() => -Infinity)
  const packed = new Map<Placed, number>()
  for (const card of cards) {
    if (card === anchor) continue
    let best = -1
    for (const [i, y] of slots.entries()) {
      if (ends[i] > card.left) continue
      if (best < 0 || Math.abs(y - card.top) < Math.abs(slots[best] - card.top)) best = i
    }
    if (best >= 0) {
      ends[best] = card.left + card.width + 2
      packed.set(card, slots[best])
    }
  }
  return cards.map((card) => packed.has(card) ? { ...card, top: packed.get(card)! } : card)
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
