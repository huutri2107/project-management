import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { downloadProjectPlanliste, getProject } from '../../projects'
import { listProjectItems, listProjectSubmissions } from '../../submissions'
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

  async function printPlanliste() {
    if (printing) return
    setPrinting(true)
    setPrintError(undefined)
    try {
      await downloadProjectPlanliste(projectId)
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
            <button
              type="button"
              className="primary"
              disabled={!project || printing}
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
