import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, setCsrfToken } from '@/services/api'

describe('API client', () => {
  afterEach(() => setCsrfToken(null))

  it('sends credentials and CSRF token for mutations', async () => {
    setCsrfToken('csrf-test-token')
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.put('/alerts/rules', { items: [] })

    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(options.credentials).toBe('include')
    expect(options.method).toBe('PUT')
    expect(new Headers(options.headers).get('X-CSRF-Token')).toBe('csrf-test-token')
  })
})
