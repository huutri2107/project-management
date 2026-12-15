import { Link } from 'react-router'

import { listProjects } from '../api/projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { useAsync } from '../../../shared/hooks/useAsync'
import { ProjectList } from '../components/ProjectList'
import { Welcome } from '../components/Welcome'

/** Overview for all imported projects and their drawing and submission totals. */
export function ProjectsPage() {
  const { data, error, reload } = useAsync(listProjects)
  const projectCount = data?.length ?? 0
  const drawingCount = data?.reduce((sum, project) => sum + project.drawing_count, 0) ?? 0
  const submissionCount = data?.reduce((sum, project) => sum + project.submission_count, 0) ?? 0

  return (
    <>
      <PageHeader
        title="Project Dashboard"
        description="Project overview, drawing volumes, and submission activity."
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading projects…" rows={4} />}
      {data?.length === 0 && <Welcome />}
      {data && data.length > 0 && (
        <>
          <section className="project-dashboard-metrics" aria-label="Project totals">
            <article className="project-dashboard-metric">
              <span>Projects</span>
              <strong>{projectCount}</strong>
            </article>
            <Link className="project-dashboard-metric" to="/ban-ve">
              <span>Drawings</span>
              <strong>{drawingCount}</strong>
            </Link>
            <Link className="project-dashboard-metric" to="/lan-gui">
              <span>Submissions</span>
              <strong>{submissionCount}</strong>
            </Link>
          </section>
          <ProjectList projects={data} onDeleted={reload} />
        </>
      )}
    </>
  )
}
