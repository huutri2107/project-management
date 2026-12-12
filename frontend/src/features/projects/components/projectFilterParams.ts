import { useSearchParams } from 'react-router'

import type { Project } from '../api/projects'

/** Bộ lọc dự án nằm trên URL (`?du-an=…`), nên tải lại và chia sẻ link vẫn giữ. */
export function writeProjectFilter(params: URLSearchParams, projectIds: string[]) {
  params.delete('du-an')
  for (const id of projectIds) params.append('du-an', id)
}

/** `filter` rỗng nghĩa là xem tất cả; id không còn tồn tại trên URL bị bỏ qua. */
export function useProjectFilter(projects: Project[]) {
  const [params, setParams] = useSearchParams()
  const filter = params.getAll('du-an').filter((id) => projects.some((p) => p.project_id === id))

  function setFilter(projectIds: string[]) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        writeProjectFilter(next, projectIds)
        return next
      },
      { replace: true },
    )
  }

  return { filter, setFilter }
}
