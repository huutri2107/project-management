import type { ProjectDrawing } from '../../projects'
import type { NextIndexMap } from './useNextIndex'

/** Chỉ bản vẽ đã gửi mới đánh dấu "đã sửa" được, và phải còn chữ kế tiếp. */
export function canRevise(drawing: ProjectDrawing, nextIndex: NextIndexMap): boolean {
  return drawing.current_index !== null && nextIndex.get(drawing.drawing_id) !== null
}

interface Props {
  drawing: ProjectDrawing
  selected: boolean
  revised: boolean
  nextIndex: NextIndexMap
}

/**
 * Index của một bản vẽ trên form. Chưa gửi: nhận `0`. Đã gửi: giữ nguyên, chỉ khi đánh dấu
 * đã sửa mới hiện `a → b`. Màu nhấn đánh dấu index mới.
 */
export function IndexChange({ drawing, selected, revised, nextIndex }: Props) {
  const current = drawing.current_index
  if (current === null) {
    return selected ? (
      <>
        <span className="index-none">first time</span>
        <span className="index next">0</span>
      </>
    ) : (
      <span className="index-none">not sent</span>
    )
  }
  return (
    <>
      <span className="index" title="Current index">
        <span className="sr-only">current </span>
        {current}
      </span>
      {selected && revised && (
        <>
          <span aria-hidden="true">→</span>
          <span className="index next" title="Index it gets in this submission">
            <span className="sr-only">becomes </span>
            {nextIndex.get(drawing.drawing_id) ?? '…'}
          </span>
        </>
      )}
    </>
  )
}
