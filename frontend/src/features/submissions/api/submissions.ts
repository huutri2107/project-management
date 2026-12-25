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
  subject: string
  status: Status
  format: Format
  channel: Channel
  additional_cost: boolean
  extra_charge_id: string | null
  overtime: boolean
  overtime_hours: number | null
  team_ids: number[]
  team_name: string | null
  has_collecting_hours: boolean
  drawing_count: number
}

export interface Team {
  team_id: number
  team_name: string
}

export interface SubmissionDetail extends Submission {
  note: string
  extra_notes: (string | null)[]
  team_names: Record<number, string>
  drawing_teams: Record<number, number>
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
  subject: string
  note: string
  extra_notes: (string | null)[]
  status: Status
  format: Format
  channel: Channel
  index_mode: IndexMode
  additional_cost: boolean
  extra_charge_id: string | null
  overtime: boolean
  overtime_hours: number | null
  team_ids: number[]
  drawing_teams: Record<number, number>
  drawing_ids: number[]
  /** Trong số trên, các bản vẽ đã sửa: sang index kế tiếp */
  revised_ids: number[]
}

export type SubmissionUpdate = Omit<NewSubmission, 'format' | 'channel'>
  | (Pick<NewSubmission, 'note' | 'extra_notes'> & Partial<Pick<NewSubmission, 'team_ids' | 'drawing_teams'>>)

export type IndexMode = 'numeric' | 'alphabetic'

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

export interface TeamsMessage {
  mentions: string
  update_mentions: string
  changes: string | null
  update_parts: { text: string; changed: boolean }[]
  share_note: boolean
  version: string | null
}

export type TeamsAction =
  | { operation: 'update'; version: string; text: string }
  | { operation: 'track'; version: string }

function teamsPath(id: number, chatId: string) {
  return `/submissions/${id}/teams-notify/${encodeURIComponent(chatId)}`
}

export function getTeamsMessage(id: number, chatId: string, signal: AbortSignal) {
  return apiFetch<TeamsMessage>(teamsPath(id, chatId), { signal })
}

export function notifyTeams(id: number, chatId: string, change?: TeamsAction) {
  return apiFetch<void>(teamsPath(id, chatId), { method: 'POST', json: change })
}

export function listTeams(signal?: AbortSignal): Promise<Team[]> {
  return apiFetch<Team[]>('/teams', { signal })
}

export function createTeam(teamName: string): Promise<Team> {
  return apiFetch<Team>('/teams', { method: 'POST', json: { team_name: teamName } })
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

export type DurationAnchor = 'start' | 'end'

export function updateSubmissionDuration(
  id: number,
  durationDays: number,
  anchor: DurationAnchor = 'start',
  headers?: HeadersInit,
): Promise<Submission> {
  return apiFetch<Submission>(`/submissions/${id}/duration`, {
    headers,
    method: 'PATCH',
    json: { duration_days: durationDays, anchor },
  })
}

export function shiftSubmissions(items: Submission[], days: number, headers?: HeadersInit) {
  return apiFetch<Submission[]>('/timeline/shift', {
    method: 'PATCH', headers,
    json: { days, items: items.map(({ project_id, submission_id, submission_date }) =>
      ({ project_id, submission_id, submission_date })) },
  })
}

export function updateSubmissionDate(id: number, submissionDate: string, headers?: HeadersInit): Promise<Submission> {
  return apiFetch<Submission>(`/submissions/${id}/date`, {
    headers,
    method: 'PATCH',
    json: { submission_date: submissionDate },
  })
}

export function updateSubmission(id: number, data: SubmissionUpdate, headers?: HeadersInit): Promise<SubmissionDetail> {
  return apiFetch<SubmissionDetail>(`/submissions/${id}`, { method: 'PATCH', json: data, headers })
}

export function createSubmission(
  projectId: string,
  data: NewSubmission,
  headers?: HeadersInit,
): Promise<SubmissionDetail> {
  return apiFetch<SubmissionDetail>(`/projects/${encodeURIComponent(projectId)}/submissions`, {
    headers,
    method: 'POST',
    json: data,
  })
}

export function markSubmissionDone(id: number, expectedIds: number[], doneIds: number[], headers?: HeadersInit) {
  return apiFetch<Submission[]>(`/submissions/${id}/done`, {
    method: 'POST',
    json: { utc_offset_minutes: -new Date().getTimezoneOffset(), expected_ids: expectedIds, done_ids: doneIds },
    headers,
  })
}

export function duplicateSubmission(id: number, headers?: HeadersInit): Promise<SubmissionDetail> {
  return apiFetch<SubmissionDetail>(`/submissions/${id}/duplicate`, { method: 'POST', headers })
}

// Danh sách id nằm trên URL nên chia nhỏ để không vượt giới hạn độ dài của máy chủ
const IDS_PER_REQUEST = 100

/** Index hiện tại và index kế tiếp của từng bản vẽ, cùng Versand Nr dự kiến. */
export async function previewNextIndex(
  projectId: string,
  drawingIds: number[],
  indexMode: IndexMode,
  submissionDate: string,
  signal?: AbortSignal,
  beforeSubmissionId?: number,
): Promise<NextIndexPreview> {
  const path = `/projects/${encodeURIComponent(projectId)}/drawings/next-index`
  const requests = []
  for (let start = 0; start < drawingIds.length; start += IDS_PER_REQUEST) {
    const query = drawingIds
      .slice(start, start + IDS_PER_REQUEST)
      .map((id) => `drawing_ids=${id}`)
      .join('&')
    requests.push(
      apiFetch<NextIndexPreview>(
        `${path}?${query}&index_mode=${indexMode}&submission_date=${encodeURIComponent(submissionDate)}${beforeSubmissionId ? `&before_submission_id=${beforeSubmissionId}` : ''}`,
        { signal },
      ),
    )
  }
  const parts = await Promise.all(requests)
  return { ...parts[0]!, drawings: parts.flatMap((part) => part.drawings) }
}

/** Chỉ xoá được lần gửi mới nhất của dự án. */
export function deleteSubmission(id: number, headers?: HeadersInit): Promise<void> {
  return apiFetch<void>(`/submissions/${id}`, { method: 'DELETE', headers })
}

/** Gỡ một bản vẽ khỏi lần gửi mới nhất; gỡ bản vẽ cuối cùng thì lần gửi bị xoá theo. */
export function deleteSubmissionItem(submissionId: number, drawingId: number): Promise<void> {
  return apiFetch<void>(`/submissions/${submissionId}/items/${drawingId}`, { method: 'DELETE' })
}

/** Sửa index của một bản vẽ trong lần gửi đã có. */
export function updateSubmissionItem(
  submissionId: number,
  drawingId: number,
  revisionIndex: string,
): Promise<SubmissionItem> {
  return apiFetch<SubmissionItem>(`/submissions/${submissionId}/items/${drawingId}`, {
    method: 'PATCH',
    json: { revision_index: revisionIndex },
  })
}

export type PdfTarget = Pick<Submission, 'submission_id' | 'versand_nr' | 'project_id'>

export function pdfFileName({ project_id, versand_nr }: PdfTarget): string {
  return `${project_id}_Versand${String(versand_nr).padStart(2, '0')}.pdf`
}

/** Tải PDF Planliste gồm các lần gửi từ 1 tới lần này. Trả về tên file đã tải. */
export function downloadSubmissionPdf(target: PdfTarget): Promise<string> {
  return apiDownload(`/submissions/${target.submission_id}/pdf`, pdfFileName(target))
}

export function xlsxFileName({ project_id, versand_nr }: PdfTarget): string {
  return `${project_id}_Planliste_${String(versand_nr).padStart(3, '0')}.xlsx`
}

export function downloadSubmissionXlsx(target: PdfTarget): Promise<string> {
  return apiDownload(`/submissions/${target.submission_id}/xlsx`, xlsxFileName(target))
}

export type BillFormat = 'xls' | 'pdf' | 'zip'

export interface BillScope {
  current: number
  groups: { nr: number; hours: number }[]
}

export interface HoursLink {
  url: string
  uploaded_at: string
  nr: number
  nt: string
}

export function getHoursLink(id: number, signal: AbortSignal): Promise<HoursLink | null> {
  return apiFetch(`/submissions/${id}/collecting-hours/onedrive`, { signal })
}

export function syncHoursLink(id: number, url: string): Promise<HoursLink> {
  return apiFetch(`/submissions/${id}/collecting-hours/onedrive`, { method: 'POST', json: { url } })
}

export function unlinkHours(id: number): Promise<void> {
  return apiFetch(`/submissions/${id}/collecting-hours/onedrive`, { method: 'DELETE' })
}

export function getBillScope(id: number): Promise<BillScope | null> {
  return apiFetch(`/submissions/${id}/bill-scope`, { method: 'POST' })
}

export function downloadBills(target: PdfTarget, format: BillFormat, numbers?: number[]): Promise<string> {
  const query = new URLSearchParams()
  for (const nr of numbers ?? []) query.append('numbers', String(nr))
  return apiDownload(
    `/submissions/${target.submission_id}/bills.${format}${numbers ? '?' + query : ''}`,
    `${target.project_id}_Bills.${format}`,
  )
}

export async function uploadCollectingHours(submissionId: number, file: File): Promise<void> {
  const form = new FormData()
  form.append('file', file)
  await apiFetch(`/submissions/${submissionId}/collecting-hours`, { method: 'POST', body: form })
}

