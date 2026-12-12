import { useEffect, useRef } from 'react'

import { pdfFileName, type PdfTarget } from '../api/submissions'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { useHotkey } from '../../../shared/hooks/useHotkey'
import { usePdfDownload } from './usePdfDownload'

/** Việc chính của ngăn kéo chi tiết: in Planliste, kèm tiến trình và kết quả. */
export function PrintPanel({ target }: { target: PdfTarget }) {
  const { state, print } = usePdfDownload(target)
  const button = useRef<HTMLButtonElement>(null)
  const nr = target.versand_nr

  useHotkey('p', print, { ctrl: true })

  // Mở ngăn kéo xong chỉ cần nhấn Enter là in
  useEffect(() => {
    if (document.activeElement === button.current!.closest('dialog')) button.current!.focus()
  }, [])

  return (
    <section className="print-panel" aria-label="Print PDF">
      <div className="print-row">
        <div>
          <strong>Planliste PDF</strong>
          <p>{nr === 1 ? 'Contains submission 1' : `Contains submissions 1 to ${nr}`}</p>
        </div>
        <button
          ref={button}
          type="button"
          className="primary large"
          aria-busy={state.name === 'working'}
          onClick={print}
        >
          {state.name === 'working' ? <span className="spinner" /> : <Icon name="print" />}
          {state.name === 'working' ? 'Creating PDF…' : 'Print PDF'}
          <kbd>Ctrl P</kbd>
        </button>
      </div>

      {state.name === 'working' && (
        <div className="print-progress" role="status">
          <i />
          Building the file from the Excel template. This takes a few seconds.
        </div>
      )}
      {state.name === 'done' && (
        <p className="print-result done" role="status">
          <Icon name="check" />
          <span>
            Downloaded <b>{state.file}</b>. Open the file to print it on paper.
          </span>
        </p>
      )}
      {state.name === 'error' && <ErrorMessage error={state.message} />}
      {state.name === 'idle' && (
        <p className="print-result">
          <Icon name="download" />
          <span>{pdfFileName(target)}</span>
        </p>
      )}
    </section>
  )
}
