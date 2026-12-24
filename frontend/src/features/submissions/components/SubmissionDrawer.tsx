import { useContext, useState } from 'react'
import { SubmissionActionContext } from './SubmissionAction'
import { useSubmissionLock } from './SubmissionLock'

import {
  deleteSubmission,
  getSubmission,
  updateSubmission,
  type SubmissionUpdate,
} from '../api/submissions'
import type { Project } from '../../projects'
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
import { SubmissionEditForm } from './SubmissionEditForm'
import { TeamsNotify, type useTeamsNotify } from './TeamsNotify'

interface Props {
  projects: Project[]
  notifications: ReturnType<typeof useTeamsNotify>
  id: number
  /** Vá»«a táº¡o xong: bÃ¡o Ä‘Ã£ lÆ°u */
  justCreated?: boolean
  /** ÄÃ£ xoÃ¡ thá»© gÃ¬ Ä‘Ã³; `gone` lÃ  cáº£ láº§n gá»­i khÃ´ng cÃ²n */
  onDeleted: (gone: boolean) => void
  onClose: () => void
}

/** Chi tiết submission, bao gồm chế độ chỉ xem cho lần gửi đã khóa. */
export function SubmissionDrawer({ projects, id, justCreated, onDeleted, onClose, notifications }: Props) {
  const perform = useContext(SubmissionActionContext)
  const { data, error, reload } = useAsync((signal) => getSubmission(id, signal), [id])
  const { isLocked } = useSubmissionLock()
  const locked = data && isLocked(data)
  const [deleting, setDeleting] = useState(false)
  const [editing, setEditing] = useState(false)
  const [editSaving, setEditSaving] = useState(false)
  const [editCanSave, setEditCanSave] = useState(false)

  async function removeSubmission() {
    if (locked) return
    await perform(headers => deleteSubmission(id, headers))
    onDeleted(true)
  }

  async function saveChanges(changes: SubmissionUpdate) {
    if (locked) return
    await perform(headers => updateSubmission(id, changes, headers))
    setEditing(false)
    reload()
    onDeleted(false)
  }

  const footer =
    data &&
    (locked ? (
      <div className="actions muted" role="status">
        <Icon name="lock" />
        Locked. Uncheck “Lock old submissions” on Timeline to edit.
      </div>
    ) : editing ? undefined : deleting ? (
        <ConfirmDelete
          question={`Delete submission #${data.versand_nr} (${plural(data.drawings.length, 'drawing')})? Later submissions will be renumbered.`}
          action="Delete submission"
          onConfirm={removeSubmission}
          onCancel={() => setDeleting(false)}
        />
      ) : (
        <div className="actions">
          <button type="button" onClick={() => setEditing(true)}>
            Edit submission
          </button>
          <button type="button" className="danger" onClick={() => setDeleting(true)}>
            <Icon name="trash" />
            Delete submission
          </button>
        </div>
      )
    )

  return (
    <Drawer
      wide={editing}
      onClose={onClose}
      eyebrow={
        !editing && data && (
          <>
            {data.project_id}
            {data.project_name && ` · ${data.project_name}`}
          </>
        )
      }
      centerLabel={
        editing && data && `${data.project_id}${data.project_name ? ` · ${data.project_name}` : ''}`
      }
      title={data ? `Submission #${data.versand_nr}` : 'Submission'}
      subtitle={data && `${weekdayName(data.submission_date)}, ${formatDate(data.submission_date)}`}
      footer={editing ? (
        <div className="actions">
          <button type="button" disabled={editSaving} onClick={() => setEditing(false)}>
            Cancel
          </button>
          <button
            type="submit"
            form="submission-edit-form"
            className="primary"
            disabled={locked || !editCanSave || editSaving}
          >
            {editSaving ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      ) : data && (
        <>
          {!deleting && <TeamsNotify submission={data} notifications={notifications} />}
          {footer}
        </>
      )}
    >
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {editing && locked && <p role="status">This submission is now locked. Unlock it on Timeline to save changes.</p>}
      {!data && !error && <Skeleton label="Loading submission…" />}
      {data && (
        <>
          {justCreated && !editing && (
            <div className="callout success saved-banner" role="status">
              <Icon name="check" />
              <span>Submission saved.</span>
            </div>
          )}
          {editing ? (
            <SubmissionEditForm
              projects={projects}
              submission={data}
              onSavingChange={setEditSaving}
              onCanSaveChange={setEditCanSave}
              onSave={saveChanges}
            />
          ) : (
            <>
              <PrintPanel key={data.drawings.length} target={data} />
              <SubmissionDetails submission={data} />
            </>
          )}
        </>
      )}
    </Drawer>
  )
}
