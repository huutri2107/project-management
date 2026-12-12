import type { ReactNode } from 'react'

interface Props {
  code: string
  /** Tô đậm chữ đang tìm */
  mark?: (text: string) => ReactNode
}

/** Mã bản vẽ; đoạn sau dấu `_` cuối (phần phân biệt các bản vẽ) được in đậm. */
export function DrawingCode({ code, mark = (text) => text }: Props) {
  const cut = code.lastIndexOf('_') + 1
  return (
    <span className="drawing-code">
      {mark(code.slice(0, cut))}
      <b>{mark(code.slice(cut))}</b>
    </span>
  )
}
