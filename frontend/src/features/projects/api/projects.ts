import { apiDownload, apiFetch } from '../../../shared/api/client'
import type { Status } from '../../../shared/lib/codes'

export interface ProjectChat {
  chat_id: string
  chat_name: string
  last_attempt: string | null
  accepted: boolean | null
}

function chatPath(projectId: string) {
  return `/projects/${encodeURIComponent(projectId)}/teams-chat`
}

export function getProjectChat(projectId: string, signal?: AbortSignal) {
  // Bound the wait for optional chat settings.
  const timeout = AbortSignal.timeout(8000)
  return apiFetch<ProjectChat | null>(chatPath(projectId), {
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  })
}

export function setProjectChat(projectId: string, chat: { name: string; webhook: string } | null) {
  return apiFetch<ProjectChat | void>(chatPath(projectId),
    chat ? { method: 'PUT', json: chat } : { method: 'DELETE' })
}

export interface SubmissionRef {
  submission_id: number
  versand_nr: number
  submission_date: string
  status: Status
}

export interface Project {
  estimated_drawing_count: number | null
  project_id: string
  project_name: string | null
  start_date: string | null
  recipient: string | null
  drawing_count: number
  submission_count: number
  /** Lần gửi có Versand Nr lớn nhất */
  last_submission: SubmissionRef | null
}

export interface HourTotals {
  nt_hours: number
  ot_hours: number
  pending_nt: number
  unreadable_nt: number
  pending_ot: number
}

export function getTotalHours(signal: AbortSignal) {
  return apiFetch<HourTotals>('/dashboard/hours', { signal })
}

export interface DashboardStats extends HourTotals {
  teams: {
    team_id: number | null
    team_name: string | null
    drawing_count: number
    submission_count: number
  }[]
  status: Record<Status, number>
  unsubmitted: number
}

export function getDashboard(projectId: string, signal: AbortSignal) {
  return apiFetch<DashboardStats>(`/projects/${encodeURIComponent(projectId)}/dashboard`, { signal })
}

export interface Drawing {
  drawing_id: number
  drawing_code: string
  drawing_name: string | null
  section: string | null
}

export interface ProjectDrawing extends Drawing {
  /** Thứ tự trong sheet, dùng chung dãy số với dòng tiêu đề nhóm */
  sort_order: number
  /** Index ở lần gửi gần nhất; null nếu chưa gửi lần nào */
  current_index: string | null
  last_versand_nr: number | null
}

/** Dòng tiêu đề nhóm trong sheet, xen giữa các bản vẽ theo sort_order */
export interface ProjectSection {
  section_id: number
  name: string
  sort_order: number
}

export interface ProjectDetail extends Project {
  has_original_planliste: boolean
  drawings: ProjectDrawing[]
  sections: ProjectSection[]
}

export function listProjects(signal?: AbortSignal): Promise<Project[]> {
  return apiFetch<Project[]>('/projects', { signal })
}

export interface DrawingFields {
  drawing_code: string
  drawing_name: string | null
}

/** `after_drawing_id` hoặc `after_section_id`: chèn ngay sau dòng này; bỏ trống thì thêm vào cuối dự án. */
export type NewDrawing = DrawingFields & {
  after_drawing_id?: number
  after_section_id?: number
}

export function createDrawing(projectId: string, data: NewDrawing): Promise<Drawing> {
  return apiFetch<Drawing>(`/projects/${encodeURIComponent(projectId)}/drawings`, {
    method: 'POST',
    json: data,
  })
}

export function updateDrawing(id: number, data: DrawingFields): Promise<Drawing> {
  return apiFetch<Drawing>(`/drawings/${id}`, { method: 'PATCH', json: data })
}

/** Đổi chỗ với bản vẽ liền trước/sau trong cùng block. */
export function moveDrawing(id: number, direction: 'up' | 'down'): Promise<void> {
  return apiFetch<void>(`/drawings/${id}/move`, { method: 'PATCH', json: { direction } })
}

export function deleteDrawing(id: number): Promise<void> {
  return apiFetch<void>(`/drawings/${id}`, { method: 'DELETE' })
}

/** `after_section_id`: chèn ngay sau tiêu đề này; bỏ trống thì thêm vào cuối sheet. */
export function createSection(
  projectId: string,
  data: { name: string; after_section_id?: number },
): Promise<ProjectSection> {
  return apiFetch<ProjectSection>(`/projects/${encodeURIComponent(projectId)}/sections`, {
    method: 'POST',
    json: data,
  })
}

export function updateSection(id: number, name: string): Promise<ProjectSection> {
  return apiFetch<ProjectSection>(`/sections/${id}`, { method: 'PATCH', json: { name } })
}

export function deleteSection(id: number): Promise<void> {
  return apiFetch<void>(`/sections/${id}`, { method: 'DELETE' })
}

export function getProject(
  projectId: string,
  signal?: AbortSignal,
  beforeSubmissionId?: number,
): Promise<ProjectDetail> {
  const query = beforeSubmissionId ? `?before_submission_id=${beforeSubmissionId}` : ''
  return apiFetch<ProjectDetail>(`/projects/${encodeURIComponent(projectId)}${query}`, { signal })
}

/** Xoá dự án cùng bản vẽ, lịch sử gửi và file Excel đã nạp. */
export function deleteProject(projectId: string): Promise<void> {
  return apiFetch<void>(`/projects/${encodeURIComponent(projectId)}`, { method: 'DELETE' })
}

export function setEstimatedCount(projectId: string, count: number) {
  return apiFetch<{ drawing_count: number }>(
    `/projects/${encodeURIComponent(projectId)}/estimated-planliste`,
    { method: 'POST', json: { drawing_count: count } },
  )
}

export function downloadMonthlyPlanliste(projectId: string, month: string): Promise<string> {
  const project = encodeURIComponent(projectId)
  return apiDownload(
    `/projects/${project}/monthly-planliste.xlsx?month=${encodeURIComponent(month)}`,
    `${projectId}_Planliste_${month}.xlsm`,
  )
}

export function getMonthlyPlanlisteAvailability(
  projectId: string,
  month: string,
  signal: AbortSignal,
): Promise<{ available: boolean }> {
  const project = encodeURIComponent(projectId)
  return apiFetch(
    `/projects/${project}/monthly-planliste-availability?month=${encodeURIComponent(month)}`,
    { signal },
  )
}

export function restorePlanliste(projectId: string, file: File): Promise<void> {
  const body = new FormData()
  body.append('file', file)
  return apiFetch(`/projects/${encodeURIComponent(projectId)}/restore-planliste`, { method: 'POST', body })
}
