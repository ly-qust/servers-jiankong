const API_BASE = (import.meta.env.VITE_API_BASE || '/api/v1').replace(/\/$/, '')
const parsedTimeout = Number(import.meta.env.VITE_REQUEST_TIMEOUT_MS || 12_000)
const REQUEST_TIMEOUT_MS = Number.isFinite(parsedTimeout) && parsedTimeout > 0 ? parsedTimeout : 12_000

let inMemoryCsrfToken: string | null = null

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly details?: unknown,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

function readCookie(name: string): string | null {
  const prefix = `${encodeURIComponent(name)}=`
  const item = document.cookie.split('; ').find((value) => value.startsWith(prefix))
  return item ? decodeURIComponent(item.slice(prefix.length)) : null
}

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token
}

export function getCsrfToken(): string | null {
  const configuredName = import.meta.env.VITE_CSRF_COOKIE_NAME || 'monitor_csrf'
  return (
    inMemoryCsrfToken ||
    readCookie(configuredName) ||
    readCookie('monitor_csrf') ||
    readCookie('server_monitor_csrf')
  )
}

function extractError(payload: unknown, fallback: string): { message: string; code?: string } {
  if (!payload || typeof payload !== 'object') return { message: fallback }
  const body = payload as Record<string, unknown>
  const detail = body.detail
  if (typeof detail === 'string') return { message: detail }
  if (detail && typeof detail === 'object') {
    const value = detail as Record<string, unknown>
    return {
      message: typeof value.message === 'string' ? value.message : fallback,
      code: typeof value.code === 'string' ? value.code : undefined,
    }
  }
  return {
    message: typeof body.message === 'string' ? body.message : fallback,
    code: typeof body.code === 'string' ? body.code : undefined,
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {},
): Promise<T> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), options.timeoutMs ?? REQUEST_TIMEOUT_MS)
  const method = (options.method || 'GET').toUpperCase()
  const headers = new Headers(options.headers)
  const csrfToken = getCsrfToken()

  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method) && csrfToken) {
    headers.set('X-CSRF-Token', csrfToken)
  }

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      method,
      headers,
      credentials: 'include',
      signal: controller.signal,
    })

    const contentType = response.headers.get('content-type') || ''
    const payload: unknown = contentType.includes('application/json') ? await response.json() : null

    if (!response.ok) {
      const fallback = response.status === 401 ? '登录已过期，请重新登录' : `请求失败（${response.status}）`
      const error = extractError(payload, fallback)
      if (response.status === 401) window.dispatchEvent(new CustomEvent('monitor:auth-expired'))
      throw new ApiError(error.message, response.status, error.code, payload)
    }
    return payload as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('请求超时，请检查服务状态', 408, 'timeout')
    }
    throw new ApiError(error instanceof Error ? error.message : '网络请求失败', 0, 'network_error')
  } finally {
    window.clearTimeout(timeout)
  }
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    apiRequest<T>(path, { method: 'PUT', body: JSON.stringify(body) }),
}
