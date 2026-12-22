import { useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'

import { listProjects } from '../api/projects'
import { latestSentByProject } from '../../submissions/latestSent'
import { listSubmissions } from '../../submissions/api/submissions'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { useAsync } from '../../../shared/hooks/useAsync'
import { Icon } from '../../../shared/components/Icon'
import { SearchInput } from '../../../shared/components/SearchInput'
import { useHotkey } from '../../../shared/hooks/useHotkey'
import { formatDate, weekdayName } from '../../../shared/lib/dates'
import { ProjectMetrics } from '../components/ProjectMetrics'
import { ProjectCharts } from '../components/ProjectCharts'
import { ProjectList } from '../components/ProjectList'
import { Welcome } from '../components/Welcome'

/** Overview for all imported projects and their drawing and submission totals. */
export function ProjectsPage() {
  const { today, isPast } = useSubmissionLock()
  const { data: result, error, reload } = useAsync(async signal => {
    const [projects, submissions] = await Promise.all([listProjects(signal), listSubmissions(signal)])
    return { projects, submissions }
  })
  const data = result?.projects
  const latestSent = useMemo(() => latestSentByProject(result?.submissions ?? [], isPast), [result, isPast])
  const [selectedId, setSelectedId] = useState<string>()
  const [query, setQuery] = useState('')
  const search = useRef<HTMLInputElement>(null)
  useHotkey('/', () => search.current?.focus(), { enabled: !!data?.length })

  const keyword = query.trim().toLowerCase()
  const visible = data?.filter((project) =>
    [project.project_id, project.project_name, project.recipient].some(
      (field) => field?.toLowerCase().includes(keyword),
    ),
  ) ?? []
  const selected = visible.find((project) => project.project_id === selectedId) ?? visible[0]

  return (
    <div className="page-wide dashboard-workspace">
      <PageHeader
        title="Project Dashboard"
        actions={
          <>
            <time dateTime={today}>
              <Icon name="calendar" />
              {weekdayName(today)}, {formatDate(today)}
            </time>
            {!!data?.length && (
              <Link to="/project-management/nap-file" className="btn primary">
                <Icon name="plus" />
                Add project
              </Link>
            )}
          </>
        }
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading projects…" rows={4} />}
      {data?.length === 0 && <Welcome />}
      {data && data.length > 0 && (
        <>
          <ProjectMetrics projects={data} latestSent={latestSent} />
          <div className="dashboard-columns">
            <section className="project-browser" aria-label="Projects">
              <header>
                <h2>Projects</h2>
                <SearchInput
                  ref={search}
                  value={query}
                  onChange={setQuery}
                  label="Search projects"
                  placeholder="Search projects"
                />
              </header>
              {selected ? (
                <ProjectList
                  projects={visible}
                  latestSent={latestSent}
                  selectedId={selected.project_id}
                  onSelect={setSelectedId}
                  onChanged={reload}
                />
              ) : (
                <div className="empty-state" role="status">
                  <p>No matching projects.</p>
                  <button type="button" onClick={() => setQuery('')}>Clear search</button>
                </div>
              )}
            </section>
            {selected && (
              <ProjectCharts
                key={selected.project_id}
                project={selected}
                scrollOnSelect={selectedId === selected.project_id}
              />
            )}
          </div>
        </>
      )}
    </div>
  )
}
