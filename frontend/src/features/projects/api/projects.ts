import { apiFetch } from '../../../shared/api/client'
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
  /** Index ở lần gửi gần nhất; null nếu chưa gửi lần nào */
  current_index: string | null
  last_versand_nr: number | null
}

export interface ProjectDetail extends Project {
  drawings: ProjectDrawing[]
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

export function getProject(projectId: string, signal?: AbortSignal): Promise<ProjectDetail> {
  return apiFetch<ProjectDetail>(`/projects/${encodeURIComponent(projectId)}`, { signal })
}

/** Xoá dự án cùng bản vẽ, lịch sử gửi và file Excel đã nạp. */
export function deleteProject(projectId: string): Promise<void> {
  return apiFetch<void>(`/projects/${encodeURIComponent(projectId)}`, { method: 'DELETE' })
}
