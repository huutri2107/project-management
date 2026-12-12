/**
 * Mã của một lần gửi (dòng 15–17 trong file Planliste) và ý nghĩa của chúng.
 * `label` là chữ trên giao diện, `note` là chú thích trong file Excel.
 */
export interface CodeMeaning {
  label: string
  note?: string
}

export type Status = 'V' | 'P' | 'F'
export type Format = 'H' | 'S'
export type Channel = 'P' | 'M' | 'W'

export const STATUS: Record<Status, CodeMeaning> = {
  V: { label: 'Preliminary', note: 'Vorabzug' },
  P: { label: 'Review', note: 'Prüfung' },
  F: { label: 'Approval', note: 'Freigabe' },
}

export const FORMAT: Record<Format, CodeMeaning> = {
  H: { label: 'Hard copy', note: 'paper' },
  S: { label: 'Soft copy', note: 'dwg+pdf' },
}

export const CHANNEL: Record<Channel, CodeMeaning> = {
  P: { label: 'Post' },
  M: { label: 'Mail' },
  W: { label: 'Website' },
}

/** 'V = Preliminary (Vorabzug)' */
export function describeCode(code: string, { label, note }: CodeMeaning): string {
  return `${code} = ${label}${note ? ` (${note})` : ''}`
}
