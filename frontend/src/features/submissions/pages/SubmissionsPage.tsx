import { ProjectFilter, Welcome } from '../../projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { plural } from '../../../shared/lib/text'
import { SubmissionTable } from '../components/SubmissionTable'
import { useSubmissionWorkspace } from '../components/useSubmissionWorkspace'

/** Mọi lần gửi của các dự án, mới nhất trước. */
export function SubmissionsPage() {
  const workspace = useSubmissionWorkspace()
  const { loaded, error, reload, projects, submissions, visible, filter } = workspace
  const ready = projects.length > 0

  return (
    <div className="page-wide list-page">
      <PageHeader
        title="Submissions"
        description="Open a row for details, or print its PDF right from the row."
        actions={
          ready && (
            <button type="button" className="primary" onClick={() => workspace.create()}>
              <Icon name="plus" />
              New submission
              <kbd>N</kbd>
            </button>
          )
        }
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
              {visible.length === submissions.length
                ? plural(submissions.length, 'submission')
                : `${visible.length} of ${plural(submissions.length, 'submission')}`}
            </span>
          </div>
          <SubmissionTable
            submissions={visible}
            selectedId={workspace.selectedId}
            onOpen={workspace.select}
          />
        </>
      )}
      {workspace.panels}
    </div>
  )
}
