import { useRef, useState } from 'react'

import { downloadSubmissionPdf, type PdfTarget } from '../api/submissions'

type PdfState =
  | { name: 'idle' }
  | { name: 'working' }
  | { name: 'done'; file: string }
  | { name: 'error'; message: string }

/** Tải PDF của một lần gửi; bấm nhiều lần khi đang tạo chỉ gọi máy chủ một lần. */
export function usePdfDownload(target: PdfTarget) {
  const [state, setState] = useState<PdfState>({ name: 'idle' })
  const busy = useRef(false)

  async function print() {
    if (busy.current) return
    busy.current = true
    setState({ name: 'working' })
    try {
      setState({ name: 'done', file: await downloadSubmissionPdf(target) })
    } catch (caught) {
      setState({ name: 'error', message: `Could not download the PDF. ${(caught as Error).message}` })
    } finally {
      busy.current = false
    }
  }

  return { state, print }
}
