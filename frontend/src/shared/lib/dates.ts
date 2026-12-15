/** Ngày dạng 'YYYY-MM-DD' (như API) và "số ngày" kể từ 1970-01-01 để tính toạ độ. */

const DAY_MS = 86_400_000

const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
]

export function toDay(iso: string): number {
  const [year, month, day] = iso.split('-').map(Number)
  return Date.UTC(year!, month! - 1, day) / DAY_MS
}

export function fromDay(day: number): string {
  return new Date(day * DAY_MS).toISOString().slice(0, 10)
}

/** Ngày hôm nay theo giờ của máy người dùng. */
export function todayIso(): string {
  const now = new Date()
  return fromDay(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / DAY_MS)
}

/** 0 = Monday … 6 = Sunday */
export function weekday(day: number): number {
  return (((day + 3) % 7) + 7) % 7
}

export function weekdayName(iso: string): string {
  return WEEKDAYS[weekday(toDay(iso))]!
}

/** 'Mon' … 'Sun' */
export function weekdayShort(day: number): string {
  return WEEKDAYS[weekday(day)]!.slice(0, 3)
}

/** Số tuần ISO 8601 (tuần bắt đầu từ Thứ Hai). */
export function isoWeekNumber(day: number): number {
  const date = new Date(day * DAY_MS)
  const thursday = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()))
  thursday.setUTCDate(thursday.getUTCDate() + 4 - (thursday.getUTCDay() || 7))
  const yearStart = Date.UTC(thursday.getUTCFullYear(), 0, 1)
  return Math.ceil(((thursday.getTime() - yearStart) / DAY_MS + 1) / 7)
}

/** '2026-03-06' -> '06 Mar 2026' (ghi tên tháng để không nhầm ngày với tháng) */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-')
  return `${day} ${MONTHS[Number(month) - 1]!.slice(0, 3)} ${year}`
}

/** '2026-03-06' -> 'March 2026' */
export function monthName(iso: string): string {
  const [year, month] = iso.split('-').map(Number)
  return `${MONTHS[month! - 1]} ${year}`
}
