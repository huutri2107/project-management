import { useEffect, useState } from 'react'

import { previewNextIndex, type IndexMode } from '../api/submissions'

/** drawing_id -> index nếu đánh dấu đã sửa; null: hết chữ; chưa có khoá: đang hỏi máy chủ */
export type NextIndexMap = Map<number, string | null>

interface Result {
  /** Dự án và danh sách id đã hỏi, để biết kết quả còn khớp lựa chọn không */
  key: string
  nextIndex: NextIndexMap
  versandNr?: number
  error?: Error
}

const EMPTY: Result = { key: '', nextIndex: new Map() }

/** Index kế tiếp của các bản vẽ đã chọn, hỏi lại máy chủ mỗi khi lựa chọn đổi. */
export function useNextIndex(
  projectId: string,
  drawingIds: number[],
  indexMode: IndexMode,
  submissionDate: string,
  beforeSubmissionId?: number,
) {
  const [result, setResult] = useState<Result>(EMPTY)
  const [attempt, setAttempt] = useState(0)
  const ids = drawingIds.join(',')
  const key = ids && `${projectId}:${ids}:${indexMode}:${submissionDate}:${beforeSubmissionId ?? ''}`

  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      previewNextIndex(
        projectId,
        ids.split(',').map(Number),
        indexMode,
        submissionDate,
        controller.signal,
        beforeSubmissionId,
      ).then(
        (preview) => {
          if (controller.signal.aborted) return
          setResult({
            key,
            versandNr: preview.next_versand_nr,
            nextIndex: new Map(preview.drawings.map((d) => [d.drawing_id, d.next_index])),
          })
        },
        (error: Error) => {
          if (!controller.signal.aborted) setResult({ key, error, nextIndex: new Map() })
        },
      )
    }, 150)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [key, attempt])

  const current = key !== '' && result.key === key
  return {
    /** Trong lúc tải lại vẫn giữ kết quả cũ để danh sách không nhấp nháy */
    nextIndex: result.nextIndex,
    versandNr: key ? result.versandNr : undefined,
    ready: current && !result.error,
    error: current ? result.error : undefined,
    retry: () => {
      setResult(EMPTY)
      setAttempt((value) => value + 1)
    },
  }
}
