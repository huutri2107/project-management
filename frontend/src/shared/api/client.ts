/** Mọi request tới backend đi qua đây. Đường dẫn truyền vào không có tiền tố /api. */

const API_BASE = '/api'
let sessionId: string | undefined

export function bindSession(id: string | undefined) {
  sessionId = id
}

export class ApiError extends Error {
  /** Mã HTTP; 0 nếu không gọi được máy chủ */
  readonly status: number
  readonly body: unknown

  constructor(message: string, status: number, body?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

async function request(path: string, init: RequestInit): Promise<Response> {
  let response: Response
  try {
    const headers = new Headers(init.headers)
    headers.set('X-Workspace-Request', '1')
    if (sessionId) headers.set('X-Workspace-Session', sessionId)
    response = await fetch(`${API_BASE}${path}`, { ...init, headers, cache: 'no-store' })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('Cannot reach the server.', 0)
  }
  if (!response.ok) {
    if (response.status === 401 && sessionId && path !== '/auth/password') {
      window.location.replace('/login')
    }
    const body: unknown = await response.json().catch(() => undefined)
    // FastAPI trả lỗi dạng { detail: "..." }
    const detail = (body as { detail?: unknown } | undefined)?.detail
    const message = typeof detail === 'string' ? detail : `The server returned an error (code ${response.status}).`
    throw new ApiError(message, response.status, body)
  }
  return response
}

/**
 * Gọi API và đọc JSON trả về.
 * Gửi JSON: truyền `json`. Tải file lên: truyền `body` là FormData.
 */
export async function apiFetch<T>(
  path: string,
  { json, ...init }: RequestInit & { json?: unknown } = {},
): Promise<T> {
  if (json !== undefined) {
    const headers = new Headers(init.headers)
    headers.set('Content-Type', 'application/json')
    init = { ...init, headers, body: JSON.stringify(json) }
  }
  const response = await request(path, init)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Tải file về máy (ví dụ PDF), dùng tên file do máy chủ đặt. Trả về tên file đã tải. */
export async function apiDownload(path: string, fallbackName: string): Promise<string> {
  const response = await request(path, {})
  const disposition = response.headers.get('Content-Disposition') ?? ''
  // Backend đặt tên dạng filename*=UTF-8''<tên đã mã hoá>
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
  const name = encoded
    ? decodeURIComponent(encoded)
    : (/filename="?([^";]+)"?/.exec(disposition)?.[1] ?? fallbackName)

  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  URL.revokeObjectURL(url)
  return name
}
