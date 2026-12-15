import { useEffect, useRef, useState } from 'react'

import {
  downloadSubmissionXlsx,
  type PdfTarget,
} from '../api/submissions'
import { Icon } from '../../../shared/components/Icon'
import { useHotkey } from '../../../shared/hooks/useHotkey'
import { usePdfDownload } from './usePdfDownload'

/** Việc chính của ngăn kéo chi tiết: in Planliste, kèm tiến trình và kết quả. */
export function PrintPanel({ target }: { target: PdfTarget }) {
  const { state, print } = usePdfDownload(target)
  const [excelState, setExcelState] = useState<
    | { name: 'idle' }
    | { name: 'working' }
    | { name: 'done'; file: string }
    | { name: 'error'; message: string }
  >({ name: 'idle' })
  const button = useRef<HTMLButtonElement>(null)

  async function downloadExcel() {
    if (excelState.name === 'working') return
    setExcelState({ name: 'working' })
    try {
      setExcelState({ name: 'done', file: await downloadSubmissionXlsx(target) })
    } catch (caught) {
      setExcelState({
        name: 'error',
        message: `Could not download the Excel file. ${(caught as Error).message}`,
      })
    }
  }

  useHotkey('p', print, { ctrl: true })

  // Mở ngăn kéo xong chỉ cần nhấn Enter là in
  useEffect(() => {
    if (document.activeElement === button.current!.closest('dialog')) button.current!.focus()
  }, [])

  return (
    <section className="print-panel" aria-label="Export Planliste files">
      <button
        ref={button}
        type="button"
        className="primary large"
        aria-busy={state.name === 'working'}
        title={state.name === 'error' ? state.message : undefined}
        onClick={print}
      >
        {state.name === 'working' ? <span className="spinner" /> : <Icon name="print" />}
        {state.name === 'working' ? 'Creating PDF…' : 'Planliste PDF'}
      </button>
      <button
        type="button"
        className="primary large"
        aria-busy={excelState.name === 'working'}
        disabled={excelState.name === 'working'}
        title={excelState.name === 'error' ? excelState.message : undefined}
        onClick={downloadExcel}
      >
        {excelState.name === 'working' ? <span className="spinner" /> : <Icon name="download" />}
        {excelState.name === 'working' ? 'Creating Excel…' : 'Planliste Excel'}
      </button>
    </section>
  )
}
