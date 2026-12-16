import { useState } from 'react'
import { Link } from 'react-router'

import type { Project } from '../api/projects'
import { formatDate } from '../../../shared/lib/dates'
import { Icon } from '../../../shared/components/Icon'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { DeleteProjectDialog } from './DeleteProjectDialog'

interface Props {
  projects: Project[]
  /** Vừa xoá một dự án: tải lại danh sách */
  onDeleted: () => void
}

/** Mỗi dự án một dòng; bấm vào dòng để xem timeline của dự án, bấm vào số để xem danh sách. */
export function ProjectList({ projects, onDeleted }: Props) {
  const [deleting, setDeleting] = useState<Project>()

  return (
    <ul className="project-list">
      {projects.map((project) => {
        const query = `du-an=${encodeURIComponent(project.project_id)}`
        const timeline = `/?${query}`
        const last = project.last_submission
        return (
          <li
            key={project.project_id}
          >
            <span className="icon-tile">
              <Icon name="folder" />
            </span>
            <div className="project-title">
              <Link to={timeline} title="Open this project on the timeline">
                {project.project_id}
              </Link>
              <small>
                {project.project_name ?? '—'}
                {project.recipient && ` · Recipient: ${project.recipient}`}
              </small>
            </div>
            <dl>
              <div>
                <dt>Drawings</dt>
                <dd>
                  <Link to={`/ban-ve?${query}`} title="Show this project's drawings">
                    {project.drawing_count}
                  </Link>
                </dd>
              </div>
              <div>
                <dt>Submissions</dt>
                <dd>
                  <Link to={`/lan-gui?${query}`} title="Show this project's submissions">
                    {project.submission_count}
                  </Link>
                </dd>
              </div>
              <div className="project-last">
                <dt>Latest submission</dt>
                <dd>
                  {last ? (
                    <Link
                      to={`/lan-gui?${query}&lan-gui=${last.submission_id}`}
                      title="Open to print the PDF"
                    >
                      #{last.versand_nr}
                      <StatusBadge status={last.status} />
                      <span className="last-date">{formatDate(last.submission_date)}</span>
                    </Link>
                  ) : (
                    <span className="muted">Nothing sent</span>
                  )}
                </dd>
              </div>
            </dl>
            <Link
              className="btn project-sheet"
              to={`/du-an/${encodeURIComponent(project.project_id)}/bang`}
            >
              <Icon name="table" />
              Edit Planliste
            </Link>
            <button
              type="button"
              className="ghost icon-button project-delete"
              aria-label={`Delete project ${project.project_id}`}
              title="Delete project"
              onClick={() => setDeleting(project)}
            >
              <Icon name="trash" />
            </button>
            <Icon name="right" />
          </li>
        )
      })}
      <li className="project-add">
        <Link className="add-tile" to="/du-an/nap-file">
          <Icon name="plus" />
          Add project
        </Link>
      </li>
      {deleting && (
        <DeleteProjectDialog
          project={deleting}
          onClose={() => setDeleting(undefined)}
          onDeleted={() => {
            setDeleting(undefined)
            onDeleted()
          }}
        />
      )}
    </ul>
  )
}
