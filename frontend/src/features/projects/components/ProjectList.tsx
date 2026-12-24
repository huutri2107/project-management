import { useState } from 'react'
import { Link } from 'react-router'

import type { Project, SubmissionRef } from '../api/projects'
import { formatDate } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import { ProjectSiteIcon } from '../../../shared/components/ProjectSiteIcon'
import { DeleteProjectDialog } from './DeleteProjectDialog'
import { EstimatedPlanliste } from './EstimatedPlanliste'
import { TeamsChat } from './TeamsChat'

interface Props {
  projects: Project[]
  latestSent: ReadonlyMap<string, SubmissionRef>
  selectedId?: string
  onSelect: (id: string) => void
  onChanged: () => void
}

export function ProjectList({ projects, latestSent, selectedId, onSelect, onChanged }: Props) {
  const [deleting, setDeleting] = useState<Project>()

  return (
    <ul className="project-list">
      {projects.map((project) => {
        const last = latestSent.get(project.project_id)
        const name = project.project_name !== project.project_id ? project.project_name : null
        return (
          <li
            key={project.project_id}
            className={selectedId === project.project_id ? 'chart-selected' : undefined}
          >
            <ProjectSiteIcon className="project-list-icon" />
            <div className="project-title">
              <button
                type="button"
                className="project-select"
                aria-pressed={selectedId === project.project_id}
                title="View project charts"
                onClick={() => onSelect(project.project_id)}
              >
                {project.project_id}
              </button>
              {(name || project.recipient) && (
                <small>
                  {name && <span>{name}</span>}
                  {name && project.recipient && ' · '}
                  {project.recipient && `Recipient: ${project.recipient}`}
                </small>
              )}
            </div>
            <div className="project-header-actions">
              <TeamsChat projectId={project.project_id} />
              <button
                type="button"
                className="ghost icon-button project-delete"
                aria-label={`Delete project ${project.project_id}`}
                title="Delete project"
                onClick={() => setDeleting(project)}
              >
                <Icon name="trash" />
              </button>
            </div>
            <dl>
              <div>
                <dt><Icon name="layers" /> Drawings</dt>
                <dd>{project.drawing_count}</dd>
              </div>
              <div>
                <dt><Icon name="send" /> Submissions</dt>
                <dd>{last?.versand_nr ?? 0}</dd>
              </div>
              <div className="project-last">
                <dt><Icon name="calendar" /> Latest submission</dt>
                <dd>
                  {last ? (
                    <time dateTime={last.submission_date}>{formatDate(last.submission_date)}</time>
                  ) : (
                    <span className="muted">Nothing sent</span>
                  )}
                </dd>
              </div>
            </dl>
            <div className="planliste-actions">
              <EstimatedPlanliste project={project} onChanged={onChanged} />
              <Link
                className="btn project-sheet"
                to={`/project-management/${encodeURIComponent(project.project_id)}/bang`}
              >
                <Icon name="table" />
                Edit Planliste
              </Link>
            </div>
          </li>
        )
      })}
      {deleting && (
        <DeleteProjectDialog
          project={deleting}
          onClose={() => setDeleting(undefined)}
          onDeleted={() => {
            setDeleting(undefined)
            onChanged()
          }}
        />
      )}
    </ul>
  )
}
