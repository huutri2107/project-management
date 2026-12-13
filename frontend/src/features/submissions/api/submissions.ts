import { apiDownload, apiFetch } from '../../../shared/api/client'
import type { Channel, Format, Status } from '../../../shared/lib/codes'
import type { Drawing } from '../../projects'

export interface Submission {
  submission_id: number
  project_id: string
  project_name: string | null
  versand_nr: number
  submission_date: string
  duration_days: number
  status: Status
  format: Format
  channel: Channel
  drawing_count: number
}

export interface SubmissionDetail extends Submission {
  drawings: (Drawing & { revision_index: string })[]
}

/** Một ô của bảng DOCUMENTLIST: bản vẽ đi trong lần gửi nào, với index gì */
export interface SubmissionItem {
  submission_id: number
  drawing_id: number
  revision_index: string
}

export interface NewSubmission {
  submission_date: string
  status: Status
  format: Format
  channel: Channel
  drawing_ids: number[]
  /** Trong số trên, các bản vẽ đã sửa: sang index kế tiếp */
  revised_ids: number[]
}

export interface NextIndexPreview {
  project_id: string
  /** Số dự kiến, chỉ chốt khi lưu */
  next_versand_nr: number
  drawings: {
    drawing_id: number
    drawing_code: string
    current_index: string | null
    /** Index nhận được nếu đánh dấu đã sửa; null khi đã hết chữ */
    next_index: string | null
  }[]
}

/** Các lần gửi của mọi dự án, theo ngày. */
export function listSubmissions(signal?: AbortSignal): Promise<Submission[]> {
  return apiFetch<Submission[]>('/submissions', { signal })
}

/** Các lần gửi của một dự án, theo Versand Nr. */
export function listProjectSubmissions(
  projectId: string,
  signal?: AbortSignal,
): Promise<Submission[]> {
  const path = `/projects/${encodeURIComponent(projectId)}/submissions`
  return apiFetch<Submission[]>(path, { signal })
}

export function listProjectItems(
  projectId: string,
  signal?: AbortSignal,
): Promise<SubmissionItem[]> {
  const path = `/projects/${encodeURIComponent(projectId)}/submission-items`
  return apiFetch<SubmissionItem[]>(path, { signal })
}

export function getSubmission(id: number, signal?: AbortSignal): Promise<SubmissionDetail> {
  return apiFetch<SubmissionDetail>(`/submissions/${id}`, { signal })
}

export function updateSubmissionDuration(id: number, durationDays: number): Promise<Submission> {
  return apiFetch<Submission>(`/submissions/${id}/duration`, {
    method: 'PATCH',
    json: { duration_days: durationDays },
  })
}

export function createSubmission(
  projectId: string,
  data: NewSubmission,
): Promise<SubmissionDetail> {
  return apiFetch<SubmissionDetail>(`/projects/${encodeURIComponent(projectId)}/submissions`, {
    method: 'POST',
    json: data,
  })
}

// Danh sách id nằm trên URL nên chia nhỏ để không vượt giới hạn độ dài của máy chủ
const IDS_PER_REQUEST = 100

/** Index hiện tại và index kế tiếp của từng bản vẽ, cùng Versand Nr dự kiến. */
export async function previewNextIndex(
  projectId: string,
  drawingIds: number[],
  signal?: AbortSignal,
): Promise<NextIndexPreview> {
  const path = `/projects/${encodeURIComponent(projectId)}/drawings/next-index`
  const requests = []
  for (let start = 0; start < drawingIds.length; start += IDS_PER_REQUEST) {
    const query = drawingIds
      .slice(start, start + IDS_PER_REQUEST)
      .map((id) => `drawing_ids=${id}`)
      .join('&')
    requests.push(apiFetch<NextIndexPreview>(`${path}?${query}`, { signal }))
  }
  const parts = await Promise.all(requests)
  return { ...parts[0]!, drawings: parts.flatMap((part) => part.drawings) }
}

/** Chỉ xoá được lần gửi mới nhất của dự án. */
export function deleteSubmission(id: number): Promise<void> {
  return apiFetch<void>(`/submissions/${id}`, { method: 'DELETE' })
}

/** Gỡ một bản vẽ khỏi lần gửi mới nhất; gỡ bản vẽ cuối cùng thì lần gửi bị xoá theo. */
export function deleteSubmissionItem(submissionId: number, drawingId: number): Promise<void> {
  return apiFetch<void>(`/submissions/${submissionId}/items/${drawingId}`, { method: 'DELETE' })
}

export type PdfTarget = Pick<Submission, 'submission_id' | 'versand_nr' | 'project_id'>

export function pdfFileName({ project_id, versand_nr }: PdfTarget): string {
  return `${project_id}_Versand${String(versand_nr).padStart(2, '0')}.pdf`
}

/** Tải PDF Planliste gồm các lần gửi từ 1 tới lần này. Trả về tên file đã tải. */
export function downloadSubmissionPdf(target: PdfTarget): Promise<string> {
  return apiDownload(`/submissions/${target.submission_id}/pdf`, pdfFileName(target))
}
