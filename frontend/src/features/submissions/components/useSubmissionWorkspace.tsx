import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'

import {
  listProjects,
  useProjectFilter,
  writeProjectFilter,
} from '../../projects'
import { useAsync } from '../../../shared/hooks/useAsync'
import { useHotkey } from '../../../shared/hooks/useHotkey'
import { todayIso } from '../../../shared/lib/dates'
import { listSubmissions, listTeams, type Submission, type SubmissionDetail } from '../api/submissions'
import { SubmissionDrawer } from './SubmissionDrawer'
import { SubmissionForm } from './SubmissionForm'
import { useTeamsNotify } from './TeamsNotify'

/**
 * Phần chung của các trang xem lần gửi (Lần gửi, Timeline): dữ liệu, bộ lọc dự án,
 * ngăn kéo chi tiết (`?lan-gui=…`) và form tạo lần gửi. Trang chỉ cần đặt `panels` vào JSX.
 */
export function useSubmissionWorkspace() {
  const [params, setParams] = useSearchParams()
  const { data, error, reload, updateData } = useAsync((signal) =>
    Promise.all([listProjects(signal), listSubmissions(signal)]),
  )
  const [projects, submissions] = useMemo(() => data ?? [[], []], [data])
  // Refresh the directory when a newly created team first appears on a submission.
  const latestTeam = useMemo(() => submissions.reduce(
    (max, submission) => Math.max(max, ...submission.team_ids), 0,
  ), [submissions])
  const { data: teams } = useAsync(
    signal => projects.length ? listTeams(signal) : Promise.resolve([]),
    [projects.length > 0, latestTeam],
  )
  const { filter, setFilter } = useProjectFilter(projects)
  // Chuỗi ổn định để useMemo không chạy lại khi bộ lọc không đổi
  const filterKey = filter.join('\n')
  const visible = useMemo(
    () => (filterKey ? submissions.filter((s) => filter.includes(s.project_id)) : submissions),
    [submissions, filterKey],
  )

  const selectedId = Number(params.get('lan-gui')) || undefined
  /** Mở (hoặc đóng) một lần gửi; `projectIds` đổi bộ lọc trong cùng một lần cập nhật URL */
  function select(id: number | undefined, projectIds?: string[]) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        if (id) next.set('lan-gui', String(id))
        else next.delete('lan-gui')
        if (projectIds) writeProjectFilter(next, projectIds)
        return next
      },
      { replace: true },
    )
  }

  /** Ngày và dự án của form tạo lần gửi; undefined là form đang đóng */
  const [creating, setCreating] = useState<{ date: string; projectId?: string }>()
  const [created, setCreated] = useState<SubmissionDetail>()
  const notifications = useTeamsNotify()

  function create(date = todayIso(), projectId = filter.length === 1 ? filter[0] : undefined) {
    setCreating({ date, projectId })
  }
  useHotkey('n', () => create(), { enabled: projects.length > 0 })

  function handleCreated(submission: SubmissionDetail) {
    setCreating(undefined)
    setCreated(submission)
    // Lần gửi mới phải thấy được dù đang lọc dự án khác
    const hidden = filter.length > 0 && !filter.includes(submission.project_id)
    select(submission.submission_id, hidden ? [...filter, submission.project_id] : undefined)
    reload()
  }

  // Apply all changed numbers together, then refresh project totals in the background.
  function refreshSubmissions(...updated: Submission[]) {
    const confirmed = new Map(updated.map(item => [item.submission_id, item]))
    updateData(([projects, submissions]) => [
      projects,
      submissions.map(item => confirmed.get(item.submission_id) ?? item),
    ])
    reload()
  }

  function handleDeleted(gone: boolean) {
    if (gone) select(undefined)
    reload()
  }

  const panels = (
    <>
      {creating && (
        <SubmissionForm
          projects={projects}
          submissions={submissions}
          initialDate={creating.date}
          initialProjectId={creating.projectId}
          onClose={() => setCreating(undefined)}
          onCreated={handleCreated}
          onUncertain={reload}
        />
      )}
      {selectedId && !creating && (
        <SubmissionDrawer
          key={selectedId}
          projects={projects}
          id={selectedId}
          notifications={notifications}
          onDeleted={handleDeleted}
          justCreated={selectedId === created?.submission_id}
          onClose={() => select(undefined)}
        />
      )}
    </>
  )

  return {
    /** Đã tải xong lần đầu */
    loaded: data !== undefined,
    error,
    reload,
    refreshSubmissions,
    teams,
    projects,
    submissions,
    /** Các lần gửi khớp bộ lọc dự án */
    visible,
    filter,
    setFilter,
    selectedId,
    select,
    create,
    created,
    panels,
  }
}
