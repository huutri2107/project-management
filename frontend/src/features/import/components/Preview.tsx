import type { ImportPreview } from '../api/imports'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { Icon } from '../../../shared/components/Icon'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import { Notes } from './Notes'

interface Props {
  preview: ImportPreview
  saving: boolean
  onConfirm: () => void
  onCancel: () => void
}

/** Xem trước: việc chính là đối chiếu số bản vẽ (tổng và theo block) rồi xác nhận. */
export function Preview({ preview, saving, onConfirm, onCancel }: Props) {
  const { drawings, start_date, recipient } = preview
  const blocks = [...Map.groupBy(drawings, (drawing) => drawing.section ?? 'No block')]

  return (
    <>
      <section className="preview-summary panel" aria-label="File summary">
        <header>
          <h2>{preview.project_id}</h2>
          <p>
            {preview.project_name}
            {recipient && ` · Recipient: ${recipient}`}
            {start_date && ` · Started ${formatDate(start_date)}`}
          </p>
        </header>

        <dl className="stats">
          <div className="main">
            <dt>Drawings counted</dt>
            <dd>{preview.drawing_count}</dd>
          </div>
          <div>
            <dt>Submissions in the file</dt>
            <dd>{preview.submission_count}</dd>
          </div>
          <div>
            <dt>Drawing entries sent</dt>
            <dd>{preview.item_count}</dd>
          </div>
        </dl>

        {blocks.length > 1 && (
          <ul className="blocks" aria-label="Drawings per block">
            {blocks.map(([section, items]) => (
              <li key={section}>
                {section} <b>{items.length}</b>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Notes summary={preview} />

      <div className="table-scroll panel">
        <table className="table">
          <thead>
            <tr>
              <th className="num">No.</th>
              <th>Drawing code</th>
              <th>Drawing name</th>
              <th className="num">Excel row</th>
            </tr>
          </thead>
          {blocks.map(([section, items]) => (
            <tbody key={section}>
              <tr className="group">
                <th colSpan={4} scope="rowgroup">
                  {section} · {plural(items.length, 'drawing')}
                </th>
              </tr>
              {items.map((drawing) => (
                <tr key={drawing.excel_row}>
                  <td className="num muted">{drawings.indexOf(drawing) + 1}</td>
                  <td className="nowrap">
                    <DrawingCode code={drawing.drawing_code} />
                  </td>
                  <td>{drawing.drawing_name}</td>
                  <td className="num muted">{drawing.excel_row}</td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>

      <div className="confirm-bar">
        <p>
          <strong>Nothing is saved yet.</strong> Check the drawing count against your Excel file.
        </p>
        <button type="button" onClick={onCancel} disabled={saving}>
          Cancel
        </button>
        <button type="button" className="primary large" onClick={onConfirm} disabled={saving}>
          {saving ? <span className="spinner" /> : <Icon name="check" />}
          {saving ? 'Saving…' : `Confirm and add ${plural(preview.drawing_count, 'drawing')}`}
        </button>
      </div>
    </>
  )
}
