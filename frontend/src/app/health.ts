import { apiFetch } from '../shared/api/client'

export interface Health {
  status: 'ok' | 'error'
  database: 'ok' | 'error'
}

/** Khi database lỗi, backend trả 503 nên hàm này ném ApiError. */
export function getHealth(signal?: AbortSignal): Promise<Health> {
  return apiFetch<Health>('/health', { signal })
}
