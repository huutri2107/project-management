import { useState } from 'react'
import { Link } from 'react-router'

import type { Project } from '../api/projects'
import { formatDate } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import { DeleteProjectDialog } from './DeleteProjectDialog'
import { EstimatedPlanliste } from './EstimatedPlanliste'

interface Props {
  projects: Project[]
  selectedId?: string
  onSelect: (id: string) => void
  onChanged: () => void
}

export function ProjectList({ projects, selectedId, onSelect, onChanged }: Props) {
  const [deleting, setDeleting] = useState<Project>()

  return (
    <ul className="project-list">
      {projects.map((project) => {
        const last = project.last_submission
        return (
          <li
            key={project.project_id}
            className={selectedId === project.project_id ? 'chart-selected' : undefined}
          >
            <span className="icon-tile">
              <Icon name="folder" />
            </span>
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
              <small>
                {project.project_name && project.project_name !== project.project_id && (
                  <>{project.project_name}{project.recipient && ' · '}</>
                )}
                {project.recipient && `Recipient: ${project.recipient}`}
              </small>
            </div>
            <dl>
              <div>
                <dt>Drawings</dt>
                <dd>{project.drawing_count}</dd>
              </div>
              <div>
                <dt>Submissions</dt>
                <dd>{project.submission_count}</dd>
              </div>
              <div className="project-last">
                <dt>Latest submission</dt>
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
            <button
              type="button"
              className="ghost icon-button project-delete"
              aria-label={`Delete project ${project.project_id}`}
              title="Delete project"
              onClick={() => setDeleting(project)}
            >
              <Icon name="trash" />
            </button>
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
