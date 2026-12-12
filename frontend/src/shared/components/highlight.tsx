import type { ReactNode } from 'react'

/** Trả về hàm bọc <mark> quanh các từ đang tìm (không phân biệt hoa thường). */
export function highlighter(terms: string[]): (text: string) => ReactNode {
  if (terms.length === 0) return (text) => text
  const escaped = terms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const pattern = new RegExp(`(${escaped.join('|')})`, 'gi')
  // split với nhóm bắt: phần khớp luôn nằm ở vị trí lẻ
  return (text) =>
    text.split(pattern).map((part, position) => (position % 2 ? <mark key={position}>{part}</mark> : part))
}
