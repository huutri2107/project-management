import { useRef, useState } from 'react'
import { Link, useParams } from 'react-router'

import { getProject, restorePlanliste, UpdatePlanliste } from '../../projects'
import { downloadSubmissionXlsx, listProjectItems, listProjectSubmissions } from '../../submissions'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import { latestSentByProject } from '../../submissions/latestSent'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { useAsync } from '../../../shared/hooks/useAsync'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import { SheetTable } from '../components/SheetTable'

/** Bảng DOCUMENTLIST của một dự án, sửa được trực tiếp như trên Excel. */
export function SheetPage() {
  const projectId = useParams().projectId!
  const [adding, setAdding] = useState(false)
  const [printing, setPrinting] = useState(false)
  const picker = useRef<HTMLInputElement>(null)
  const [restoring, setRestoring] = useState(false)
  const [restoredId, setRestoredId] = useState<string>()
  const [printError, setPrintError] = useState<Error>()
  const { data, error, reload } = useAsync(
    (signal) =>
      Promise.all([
        getProject(projectId, signal),
        listProjectSubmissions(projectId, signal),
        listProjectItems(projectId, signal),
      ]),
    [projectId],
  )
  const [project, submissions, items] = data ?? []
  const { isPast } = useSubmissionLock()
  const latestSent = latestSentByProject(submissions ?? [], isPast).get(projectId)
  const missingOriginal = project?.project_id === projectId && !project.has_original_planliste

  async function restore(file: File) {
    if (restoring || !missingOriginal) return
    setPrintError(undefined)
    setRestoring(true)
    try {
      await restorePlanliste(projectId, file)
      setRestoredId(projectId)
      reload()
    } catch (caught) {
      setPrintError(caught instanceof Error ? caught : new Error('Could not restore the Planliste.'))
    } finally {
      setRestoring(false)
    }
  }

  async function printPlanliste() {
    if (printing || missingOriginal || !latestSent) return
    setPrinting(true)
    setPrintError(undefined)
    try {
      // A different tab may have renumbered or rescheduled a submission since this sheet opened.
      const current = await listProjectSubmissions(projectId)
      const target = latestSentByProject(current, isPast).get(projectId)
      if (!target) {
        reload()
        throw new Error('No submissions have been sent for this project yet.')
      }
      await downloadSubmissionXlsx(target)
    } catch (caught) {
      setPrintError(
        caught instanceof Error ? caught : new Error('Could not download the Planliste Excel file.'),
      )
    } finally {
      setPrinting(false)
    }
  }

  return (
    <div className="page-wide list-page">
      <PageHeader
        title={projectId}
        description={
          project &&
          [
            'Document list',
            project.project_name,
            project.recipient && `Recipient: ${project.recipient}`,
            project.start_date && `Start: ${formatDate(project.start_date)}`,
            plural(project.drawing_count, 'drawing'),
            plural(project.submission_count, 'submission'),
          ]
            .filter(Boolean)
            .join(' · ')
        }
        actions={
          <>
            {project && !missingOriginal && <UpdatePlanliste projectId={projectId} latest={project.last_submission?.versand_nr} onChanged={reload} />}
            <button
              type="button"
              className="primary"
              disabled={!latestSent || missingOriginal || printing}
              title={latestSent ? `Export through submission #${latestSent.versand_nr}` : 'No submissions sent yet'}
              onClick={() => void printPlanliste()}
            >
              {printing ? <span className="spinner" /> : <Icon name="download" />}
              Print Planliste
            </button>
            <Link className="btn" to="/project-management">
              <Icon name="left" />
              Projects
            </Link>
          </>
        }
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {missingOriginal && (
        <div className="callout info">
          <Icon name="upload" />
          <span>
            Select the original Excel file for <strong>{projectId}</strong> to enable exports.
            Your current drawings and submission history will stay unchanged.
          </span>
          <input
            type="file"
            ref={picker}
            hidden
            accept=".xlsx,.xlsm"
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = ''
              if (file) void restore(file)
            }}
          />
          <button type="button" className="primary" disabled={restoring} onClick={() => picker.current?.click()}>
            {restoring ? 'Restoring…' : 'Restore Planliste'}
          </button>
        </div>
      )}
      {restoredId === projectId && project?.has_original_planliste && (
        <div className="callout success" role="status">Original Planliste restored. You can now export this project.</div>
      )}
      {printError && <ErrorMessage error={printError} />}
      {!data && !error && <Skeleton label="Loading the sheet…" rows={8} />}
      {project && (
        <SheetTable
          projectId={projectId}
          drawings={project.drawings}
          sections={project.sections}
          submissions={submissions!}
          items={items!}
          adding={adding}
          onAddingChange={setAdding}
          onChanged={reload}
        />
      )}
    </div>
  )
}
