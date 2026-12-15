import { useMemo, useState } from 'react'

import { ProjectFilter, Welcome } from '../../projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { plural } from '../../../shared/lib/text'
import { SubmissionTable } from '../components/SubmissionTable'
import {
  EMPTY_SUBMISSION_FILTERS,
  filterSubmissions,
  SubmissionFilters,
  type SubmissionFilterValues,
} from '../components/SubmissionFilters'
import { useSubmissionWorkspace } from '../components/useSubmissionWorkspace'

/** Mọi lần gửi của các dự án, mới nhất trước. */
export function SubmissionsPage() {
  const workspace = useSubmissionWorkspace()
  const { loaded, error, reload, projects, submissions, visible, filter } = workspace
  const ready = projects.length > 0
  const [filters, setFilters] = useState<SubmissionFilterValues>(EMPTY_SUBMISSION_FILTERS)
  const filtered = useMemo(
    () => filterSubmissions(visible, filters),
    [visible, filters],
  )

  return (
    <div className="page-wide list-page">
      <PageHeader
        title="Submissions"
        description="Open a row for details, or print its PDF right from the row."
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!loaded && !error && <Skeleton label="Loading submissions…" rows={8} />}
      {loaded && !ready && <Welcome />}

      {ready && (
        <>
          <div className="list-toolbar">
            <ProjectFilter
              projects={projects}
              selected={filter}
              onChange={workspace.setFilter}
            />
            <span role="status">
              {filtered.length === submissions.length
                ? plural(submissions.length, 'submission')
                : `${filtered.length} of ${plural(submissions.length, 'submission')}`}
            </span>
          </div>
          <SubmissionFilters filters={filters} onChange={setFilters} />
          <SubmissionTable
            submissions={filtered}
            emptyMessage={submissions.length > 0 ? 'No submissions match these filters.' : undefined}
            selectedId={workspace.selectedId}
            onOpen={workspace.select}
            onUploadComplete={reload}
          />
        </>
      )}
      {workspace.panels}
    </div>
  )
}
