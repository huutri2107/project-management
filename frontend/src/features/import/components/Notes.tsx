import type { ImportSummary } from '../api/imports'
import { Icon } from '../../../shared/components/Icon'
import { plural } from '../../../shared/lib/text'

/** Cảnh báo và các dòng không được nạp. */
export function Notes({ summary }: { summary: ImportSummary }) {
  const { warnings, skipped_rows } = summary
  return (
    <>
      {warnings.length > 0 && (
        <div className="callout warning" role="alert">
          <Icon name="alert" />
          <div>
            <strong>Warnings ({warnings.length})</strong>
            <ul>
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {skipped_rows.length > 0 && (
        <details className="skipped">
          <summary>{plural(skipped_rows.length, 'row')} skipped for lack of a drawing code</summary>
          <ul>
            {skipped_rows.map((row) => (
              <li key={row.excel_row}>
                <span>Row {row.excel_row}</span> {row.text}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  )
}
