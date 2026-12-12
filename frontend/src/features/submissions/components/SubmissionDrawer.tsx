import { useState } from 'react'

import {
  deleteSubmission,
  deleteSubmissionItem,
  getSubmission,
  type Submission,
} from '../api/submissions'
import { useAsync } from '../../../shared/hooks/useAsync'
import { formatDate, weekdayName } from '../../../shared/lib/dates'
import { Drawer } from '../../../shared/components/Drawer'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Skeleton } from '../../../shared/components/Loading'
import { plural } from '../../../shared/lib/text'
import { ConfirmDelete } from './ConfirmDelete'
import { PrintPanel } from './PrintPanel'
import { SubmissionDetails } from './SubmissionDetails'

interface Props {
  id: number
  /** Các lần gửi đã tải, để biết lần này có phải mới nhất của dự án không */
  submissions: Submission[]
  /** Vừa tạo xong: báo đã lưu */
  justCreated?: boolean
  /** Đã xoá thứ gì đó; `gone` là cả lần gửi không còn */
  onDeleted: (gone: boolean) => void
  onClose: () => void
}

/** Chi tiết một lần gửi: in PDF; lần mới nhất của dự án còn xoá được. */
export function SubmissionDrawer({ id, submissions, justCreated, onDeleted, onClose }: Props) {
  const { data, error, reload } = useAsync((signal) => getSubmission(id, signal), [id])
  const [deleting, setDeleting] = useState(false)

  const latestNr = Math.max(
    0,
    ...submissions.filter((s) => s.project_id === data?.project_id).map((s) => s.versand_nr),
  )
  // `>=`: lần vừa tạo có thể chưa kịp vào danh sách
  const isLatest = data !== undefined && latestNr > 0 && data.versand_nr >= latestNr

  async function removeSubmission() {
    await deleteSubmission(id)
    onDeleted(true)
  }

  async function removeDrawing(drawingId: number) {
    const last = data!.drawings.length === 1
    await deleteSubmissionItem(id, drawingId)
    if (!last) reload()
    onDeleted(last)
  }

  const footer =
    data &&
    (isLatest ? (
      deleting ? (
        <ConfirmDelete
          question={`Delete submission #${data.versand_nr} (${plural(data.drawings.length, 'drawing')})? Index and status go back to how they were before it. This cannot be undone.`}
          action="Delete submission"
          onConfirm={removeSubmission}
          onCancel={() => setDeleting(false)}
        />
      ) : (
        <button type="button" className="danger" onClick={() => setDeleting(true)}>
          <Icon name="trash" />
          Delete submission
        </button>
      )
    ) : (
      latestNr > 0 && (
        <p className="delete-note">Only #{latestNr}, the latest submission, can be deleted.</p>
      )
    ))

  return (
    <Drawer
      onClose={onClose}
      eyebrow={
        data && (
          <>
            {data.project_id}
            {data.project_name && ` · ${data.project_name}`}
          </>
        )
      }
      title={data ? `Submission #${data.versand_nr}` : 'Submission'}
      subtitle={data && `${weekdayName(data.submission_date)}, ${formatDate(data.submission_date)}`}
      footer={footer}
    >
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading submission…" />}
      {data && (
        <>
          {justCreated && (
            <div className="callout success saved-banner" role="status">
              <Icon name="check" />
              <span>Submission saved. You can print the PDF now.</span>
            </div>
          )}
          {/* Đổi số bản vẽ thì bỏ thông báo "đã tải" của bản PDF cũ */}
          <PrintPanel key={data.drawings.length} target={data} />
          <SubmissionDetails submission={data} onRemove={isLatest ? removeDrawing : undefined} />
        </>
      )}
    </Drawer>
  )
}
