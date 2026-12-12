import { Link, useParams } from 'react-router'

import { getProject } from '../../projects'
import { listProjectItems, listProjectSubmissions } from '../../submissions'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { useAsync } from '../../../shared/hooks/useAsync'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'
import { SheetTable } from '../components/SheetTable'

/** Bảng DOCUMENTLIST của một dự án như hiện tại, chỉ để xem. */
export function SheetPage() {
  const projectId = useParams().projectId!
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
          <Link className="btn" to="/du-an">
            <Icon name="left" />
            Projects
          </Link>
        }
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading the sheet…" rows={8} />}
      {project && (
        <SheetTable drawings={project.drawings} submissions={submissions!} items={items!} />
      )}
    </div>
  )
}
