import type { PdfTarget } from '../api/submissions'
import { Icon } from '../../../shared/components/Icon'
import { usePdfDownload } from './usePdfDownload'

/** Nút In PDF gọn, dùng trong danh sách: in được mà không cần mở lần gửi. */
export function PdfButton({ target }: { target: PdfTarget }) {
  const { state, print } = usePdfDownload(target)
  const { name } = state
  const what = `Print PDF for submission #${target.versand_nr} of ${target.project_id}`

  return (
    <button
      type="button"
      className={`small pdf-button ${name}`}
      title={name === 'error' ? state.message : what}
      aria-label={what}
      aria-busy={name === 'working'}
      onClick={print}
    >
      {name === 'working' ? (
        <span className="spinner" />
      ) : (
        <Icon name={name === 'done' ? 'check' : name === 'error' ? 'alert' : 'print'} />
      )}
      {name === 'working' && 'Creating…'}
      {name === 'done' && 'Downloaded'}
      {name === 'error' && 'Failed, retry'}
      {name === 'idle' && 'PDF'}
      <span className="sr-only" role="status">
        {name === 'error' && state.message}
      </span>
    </button>
  )
}
