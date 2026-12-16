import { apiDownload, apiFetch } from '../../../shared/api/client'
import type { Status } from '../../../shared/lib/codes'

export interface SubmissionRef {
  submission_id: number
  versand_nr: number
  submission_date: string
  status: Status
}

export interface Project {
  project_id: string
  project_name: string | null
  start_date: string | null
  recipient: string | null
  drawing_count: number
  submission_count: number
  /** Lần gửi có Versand Nr lớn nhất */
  last_submission: SubmissionRef | null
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
  drawings: ProjectDrawing[]
  sections: ProjectSection[]
}

export function listProjects(signal?: AbortSignal): Promise<Project[]> {
  return apiFetch<Project[]>('/projects', { signal })
}

export interface DrawingListItem extends ProjectDrawing {
  project_id: string
}

/** Bản vẽ của mọi dự án, theo dự án rồi theo thứ tự trong file. */
export function listDrawings(signal?: AbortSignal): Promise<DrawingListItem[]> {
  return apiFetch<DrawingListItem[]>('/drawings', { signal })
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

export function downloadMonthlyPlanliste(projectId: string, month: string): Promise<string> {
  const project = encodeURIComponent(projectId)
  return apiDownload(
    `/projects/${project}/monthly-planliste.xlsx?month=${encodeURIComponent(month)}`,
    `${projectId}_Planliste_${month}.xlsm`,
  )
}

/** Tải file Excel Planliste dựng từ đúng mẫu Excel ban đầu của dự án. */
export function downloadProjectPlanliste(projectId: string): Promise<string> {
  const project = encodeURIComponent(projectId)
  return apiDownload(`/projects/${project}/planliste.xlsx`, `${projectId}_Planliste.xlsm`)
}
