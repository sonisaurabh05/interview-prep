import { beforeEach, describe, expect, it, vi } from 'vitest'
import { request, setSessionExpiredHandler, tokens, tokenUser } from './http'

const reply = (status, body) => new Response(JSON.stringify(body), { status })

describe('request', () => {
  const expired = vi.fn()
  beforeEach(() => {
    const store = new Map()
    vi.stubGlobal('localStorage', {
      getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: (k) => store.delete(k),
    })
    expired.mockReset()
    setSessionExpiredHandler(expired)
    tokens.save({ access_token: 'old', refresh_token: 'refresh' })
  })

  it('refreshes once for parallel requests, then retries them', async () => {
    const fetch = vi.fn(async (url, { headers }) => {
      if (url.endsWith('/auth/refresh')) return reply(200, { access_token: 'new' })
      return headers.Authorization === 'Bearer new' ? reply(200, { ok: true }) : reply(401, {})
    })
    vi.stubGlobal('fetch', fetch)
    expect(await Promise.all([request('/a'), request('/b')])).toEqual([{ ok: true }, { ok: true }])
    expect(fetch.mock.calls.filter(([url]) => url.endsWith('/auth/refresh'))).toHaveLength(1)
    expect(tokens.refresh).toBe('refresh')
  })

  it('signs out when the refresh token is rejected', async () => {
    vi.stubGlobal('fetch', async () => reply(401, {}))
    await expect(request('/a')).rejects.toMatchObject({ status: 401 })
    expect(expired).toHaveBeenCalledOnce()
    expect(tokens.access).toBeNull()
  })

  it('stays signed in when the server is unreachable', async () => {
    vi.stubGlobal('fetch', async () => { throw new TypeError('network') })
    await expect(request('/a')).rejects.toMatchObject({ status: 0 })
    expect(expired).not.toHaveBeenCalled()
    expect(tokens.access).toBe('old')
  })

  it('treats a failed login as an error, not an expired session', async () => {
    vi.stubGlobal('fetch', async () => reply(401, { error: 'Incorrect email or password' }))
    await expect(request('/auth/login', { auth: false })).rejects.toThrow('Incorrect email or password')
    expect(expired).not.toHaveBeenCalled()
  })
  it('does not sign back in when another tab signs out during a refresh', async () => {
    vi.stubGlobal('fetch', async (url) => {
      if (!url.endsWith('/auth/refresh')) return reply(401, {})
      tokens.clear()
      return reply(200, { access_token: 'new' })
    })
    await expect(request('/a')).rejects.toMatchObject({ status: 401 })
    expect(tokens.access).toBeNull()
  })

  it('never repeats a request as a different user', async () => {
    const tokenFor = (sub) => `x.${btoa(JSON.stringify({ sub: String(sub) }))}.x`
    tokens.save({ access_token: tokenFor(1), refresh_token: tokenFor(1) })
    const used = []
    vi.stubGlobal('fetch', async (url, { headers }) => {
      used.push(headers.Authorization)
      if (url.endsWith('/auth/refresh')) tokens.save({ access_token: tokenFor(2), refresh_token: tokenFor(2) })
      return reply(401, {})
    })
    await expect(request('/a', { method: 'POST' })).rejects.toMatchObject({ status: 401 })
    expect(used).not.toContain(`Bearer ${tokenFor(2)}`)
    expect(tokenUser(tokens.access)).toBe(2)
  })
})
