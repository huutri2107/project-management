import { apiFetch } from '../../../shared/api/client'

export interface SkippedRow {
  excel_row: number
  text: string
}

export interface ImportDrawing {
  excel_row: number
  drawing_code: string
  drawing_name: string | null
  section: string | null
}

export interface ImportSummary {
  project_id: string
  project_name: string | null
  drawing_count: number
  submission_count: number
  item_count: number
  skipped_rows: SkippedRow[]
  warnings: string[]
}

export interface ImportPreview extends ImportSummary {
  start_date: string | null
  recipient: string | null
  drawings: ImportDrawing[]
}

function upload<T>(step: 'preview' | 'confirm', file: File, signal?: AbortSignal): Promise<T> {
  const body = new FormData()
  body.append('file', file)
  return apiFetch<T>(`/projects/import/${step}`, { method: 'POST', body, signal })
}

/** Đọc file và trả về những gì sẽ được nạp; không lưu gì. */
export function previewImport(file: File, signal: AbortSignal): Promise<ImportPreview> {
  return upload('preview', file, signal)
}

export function confirmImport(file: File): Promise<ImportSummary> {
  return upload('confirm', file)
}
