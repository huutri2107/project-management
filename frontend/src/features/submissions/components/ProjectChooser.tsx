import type { Project } from '../../projects'
import { formatDate } from '../../../shared/lib/dates'
import { plural } from '../../../shared/lib/text'

interface Props {
  projects: Project[]
  onChoose: (projectId: string) => void
}

/** Khi chưa chọn dự án: chọn bằng một lần bấm thay vì mở danh sách thả xuống. */
export function ProjectChooser({ projects, onChoose }: Props) {
  return (
    <div className="project-chooser">
      <h3>Which project are you sending drawings for?</h3>
      <ul>
        {projects.map((project, position) => {
          const last = project.last_submission
          return (
            <li key={project.project_id}>
              <button
                type="button"
                data-autofocus={position === 0 || undefined}
                onClick={() => onChoose(project.project_id)}
              >
                <span>
                  <strong>{project.project_id}</strong>
                  <small>{project.project_name}</small>
                </span>
                <small>
                  {plural(project.drawing_count, 'drawing')}
                  {last && ` · latest #${last.versand_nr}, ${formatDate(last.submission_date)}`}
                </small>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
