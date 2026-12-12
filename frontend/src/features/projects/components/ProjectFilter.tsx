import type { Project } from '../api/projects'
import { Icon } from '../../../shared/components/Icon'
import { usePopover } from '../../../shared/hooks/usePopover'

interface Props {
  projects: Project[]
  /** Rỗng nghĩa là xem tất cả */
  selected: string[]
  onChange: (selected: string[]) => void
  /** Số ghi cạnh mỗi dự án; mặc định là số lần gửi */
  countOf?: (project: Project) => number
}

/** Lọc theo một hoặc nhiều dự án. */
export function ProjectFilter(props: Props) {
  const { projects, selected, onChange } = props
  const countOf = props.countOf ?? ((project: Project) => project.submission_count)
  const { open, setOpen, rootProps } = usePopover()

  const label =
    selected.length === 0
      ? 'All projects'
      : selected.length === 1
        ? selected[0]
        : `${selected.length} projects`

  function toggle(id: string) {
    onChange(selected.includes(id) ? selected.filter((other) => other !== id) : [...selected, id])
  }

  return (
    <div className="menu" {...rootProps}>
      <button
        type="button"
        className={selected.length ? 'small active' : 'small'}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <Icon name="folder" />
        {label}
        <Icon name="down" />
      </button>
      {open && (
        <div className="menu-panel" role="group" aria-label="Filter by project">
          <label className="menu-item">
            <input type="checkbox" checked={selected.length === 0} onChange={() => onChange([])} />
            <span>All projects</span>
          </label>
          <hr />
          {projects.map((project) => (
            <label className="menu-item" key={project.project_id}>
              <input
                type="checkbox"
                checked={selected.includes(project.project_id)}
                onChange={() => toggle(project.project_id)}
              />
              <span>
                {project.project_id}
                {project.project_name && <small>{project.project_name}</small>}
              </span>
              <em>{countOf(project)}</em>
            </label>
          ))}
        </div>
      )}
    </div>
  )
}
