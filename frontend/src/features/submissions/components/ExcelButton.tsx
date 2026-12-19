import { useRef, useState } from 'react'

import { downloadSubmissionXlsx, type PdfTarget } from '../api/submissions'
import { Icon } from '../../../shared/components/Icon'

type DownloadState =
  | { name: 'idle' }
  | { name: 'working' }
  | { name: 'done'; file: string }
  | { name: 'error'; message: string }

/** Download the Planliste Excel for one submission directly from the table. */
export function ExcelButton({ target }: { target: PdfTarget }) {
  const [state, setState] = useState<DownloadState>({ name: 'idle' })
  const busy = useRef(false)
  const label = `Download Excel for submission #${target.versand_nr} of ${target.project_id}`

  async function download() {
    if (busy.current) return
    busy.current = true
    setState({ name: 'working' })
    try {
      setState({ name: 'done', file: await downloadSubmissionXlsx(target) })
    } catch (caught) {
      setState({ name: 'error', message: `Could not download the Excel file. ${(caught as Error).message}` })
    } finally {
      busy.current = false
    }
  }

  return (
    <button
      type="button"
      className={`small excel-button ${state.name}`}
      title={state.name === 'error' ? state.message : label}
      aria-label={label}
      aria-busy={state.name === 'working'}
      disabled={state.name === 'working'}
      onClick={download}
    >
      {state.name === 'working' ? <span className="spinner" /> : <Icon name={state.name === 'done' ? 'check' : state.name === 'error' ? 'alert' : 'download'} />}
      {state.name === 'working' ? 'Creating…' : state.name === 'done' ? 'Downloaded' : state.name === 'error' ? 'Failed, retry' : 'Excel'}
    </button>
  )
}
