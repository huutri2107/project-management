import { useState } from 'react'

import type { SubmissionDetail } from '../api/submissions'
import { CHANNEL, FORMAT, STATUS, type CodeMeaning } from '../../../shared/lib/codes'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { Icon } from '../../../shared/components/Icon'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { plural } from '../../../shared/lib/text'
import { ConfirmDelete } from './ConfirmDelete'

interface Props {
  submission: SubmissionDetail
  /** Gỡ một bản vẽ; không truyền thì chỉ xem */
  onRemove?: (drawingId: number) => Promise<void>
}

/** Thông tin lần gửi và các bản vẽ kèm index, nhóm theo section. */
export function SubmissionDetails({ submission, onRemove }: Props) {
  const { drawings, status, format, channel, versand_nr } = submission
  /** Bản vẽ đang được hỏi lại trước khi gỡ */
  const [removing, setRemoving] = useState<number>()
  return (
    <>
      <dl className="properties">
        <dt>Status</dt>
        <dd>
          <StatusBadge status={status} withLabel />
          <small>{STATUS[status].note}</small>
        </dd>
        <dt>Format</dt>
        <dd>
          <CodeValue code={format} meaning={FORMAT[format]} />
        </dd>
        <dt>Channel</dt>
        <dd>
          <CodeValue code={channel} meaning={CHANNEL[channel]} />
        </dd>
      </dl>

      <div className="sent-heading">
        <h3>{plural(drawings.length, 'drawing')}</h3>
        {drawings.length > 0 && <span>Index in this submission</span>}
      </div>
      {drawings.length === 0 ? (
        <p className="muted">No drawings are recorded for this submission.</p>
      ) : (
        <ul className="sent-list">
          {drawings.map((drawing, position) => (
            <li key={drawing.drawing_id}>
              {drawing.section !== drawings[position - 1]?.section && drawing.section && (
                <h4>{drawing.section}</h4>
              )}
              <div className="sent-row">
                <div>
                  <DrawingCode code={drawing.drawing_code} />
                  <small>{drawing.drawing_name}</small>
                </div>
                <span className="index">
                  <span className="sr-only">index </span>
                  {drawing.revision_index}
                </span>
                {onRemove && (
                  <button
                    type="button"
                    className="ghost icon-button"
                    aria-label={`Remove ${drawing.drawing_code}`}
                    title="Remove from this submission"
                    onClick={() => setRemoving(drawing.drawing_id)}
                  >
                    <Icon name="trash" />
                  </button>
                )}
              </div>
              {onRemove && removing === drawing.drawing_id && (
                <ConfirmDelete
                  question={
                    drawings.length === 1
                      ? `This is the only drawing, so submission #${versand_nr} will be deleted too. This cannot be undone.`
                      : `Remove this drawing from submission #${versand_nr}? This cannot be undone.`
                  }
                  action={drawings.length === 1 ? 'Delete submission' : 'Remove'}
                  onConfirm={async () => {
                    await onRemove(drawing.drawing_id)
                    setRemoving(undefined)
                  }}
                  onCancel={() => setRemoving(undefined)}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

/** "S  Soft copy  dwg+pdf" */
function CodeValue({ code, meaning }: { code: string; meaning: CodeMeaning }) {
  return (
    <>
      <b className="code-letter">{code}</b>
      {meaning.label}
      {meaning.note && <small>{meaning.note}</small>}
    </>
  )
}
