import { useState } from 'react'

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

interface Props {
  projects: Project[]
  id: number
  /** Vá»«a táº¡o xong: bÃ¡o Ä‘Ã£ lÆ°u */
  justCreated?: boolean
  /** ÄÃ£ xoÃ¡ thá»© gÃ¬ Ä‘Ã³; `gone` lÃ  cáº£ láº§n gá»­i khÃ´ng cÃ²n */
  onDeleted: (gone: boolean) => void
  onClose: () => void
}

/** Chi tiáº¿t submission; cÃ³ thá»ƒ chá»‰nh sá»­a hoáº·c xÃ³a má»i láº§n gá»­i. */
export function SubmissionDrawer({ projects, id, justCreated, onDeleted, onClose }: Props) {
  const { data, error, reload } = useAsync((signal) => getSubmission(id, signal), [id])
  const [deleting, setDeleting] = useState(false)
  const [editing, setEditing] = useState(false)
  const [editSaving, setEditSaving] = useState(false)
  const [editCanSave, setEditCanSave] = useState(false)

  async function removeSubmission() {
    await deleteSubmission(id)
    onDeleted(true)
  }

  async function saveChanges(changes: SubmissionUpdate) {
    await updateSubmission(id, changes)
    setEditing(false)
    reload()
    onDeleted(false)
  }

  const footer =
    data &&
    (editing ? undefined : deleting ? (
        <ConfirmDelete
          question={`Delete submission #${data.versand_nr} (${plural(data.drawings.length, 'drawing')})? Later submissions will be renumbered. This cannot be undone.`}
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
            disabled={!editCanSave || editSaving}
          >
            {editSaving ? 'Savingâ€¦' : 'Save changes'}
          </button>
        </div>
      ) : footer}
    >
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading submissionâ€¦" />}
      {data && (
        <>
          {justCreated && (
            <div className="callout success saved-banner" role="status">
              <Icon name="check" />
              <span>Submission saved. You can print the PDF now.</span>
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
