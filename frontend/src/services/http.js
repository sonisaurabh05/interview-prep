/** HTTP client: adds the access token, refreshes it once when it expires, and normalises errors. */
export const API_BASE_URL = import.meta.env?.VITE_API_BASE_URL || '/api/v1'

export class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fields = fields
  }
}

export const tokens = {
  get access() { return localStorage.getItem('access_token') },
  get refresh() { return localStorage.getItem('refresh_token') },
  save({ access_token, refresh_token }) {
    localStorage.setItem('access_token', access_token)
    if (refresh_token) localStorage.setItem('refresh_token', refresh_token)
  },
  clear() {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  },
}

/** The user a token belongs to. Only used to notice an account switch: the server does the checking. */
export function tokenUser(token) {
  try {
    return Number(JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub)
  } catch {
    return null
  }
}

let onExpired = () => {}
export const setSessionExpiredHandler = (handler) => { onExpired = handler }

async function send(path, { method = 'GET', json, form, timeout = form ? 180_000 : 90_000 } = {}, token) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (json !== undefined) headers['Content-Type'] = 'application/json'
  // Uploads and AI requests may be slow. A free host needs up to a minute to wake the server for anything else.
  const signal = AbortSignal.timeout?.(timeout)
  try {
    return await fetch(API_BASE_URL + path, {
      method, headers, signal, body: json !== undefined ? JSON.stringify(json) : form,
    })
  } catch {
    throw new ApiError("We can't reach the server. Check that it is running and try again.", 0)
  }
}

// Parallel requests that expire together share one refresh.
let refreshing = null
function refreshAccessToken() {
  refreshing ??= (async () => {
    const used = tokens.refresh
    if (!used) return false
    const response = await send('/auth/refresh', { method: 'POST' }, used)
    // Another tab signed out or switched account meanwhile: its tokens win over this answer.
    if (tokens.refresh !== used) return tokenUser(tokens.access) === tokenUser(used)
    if (response.status === 401) return false
    if (!response.ok) throw new ApiError('Something went wrong. Please try again.', response.status)
    tokens.save(await response.json())
    return true
  })().finally(() => { refreshing = null })
  return refreshing
}

/** `auth: false` is for endpoints where a 401 means a wrong password, not an expired session. */
export async function request(path, { auth = true, blob = false, ...options } = {}) {
  const usedToken = auth ? tokens.access : null
  let response = await send(path, options, usedToken)
  if (auth && response.status === 401) {
    if (await refreshAccessToken()) response = await send(path, options, tokens.access)
    if (response.status === 401) {
      // Another tab may have signed in as someone else meanwhile. Leave that session alone.
      if (!tokens.access || tokenUser(tokens.access) === tokenUser(usedToken)) {
        tokens.clear()
        onExpired()
      }
      throw new ApiError('Your session has expired. Please sign in again.', 401)
    }
  }
  if (response.ok) return blob ? response.blob() : response.json()
  const body = await response.json().catch(() => ({}))
  const fallback = response.status >= 502 ? "We can't reach the server. Check that it is running and try again."
    : 'Something went wrong. Please try again.'
  throw new ApiError(body.error || fallback, response.status, body.fields)
}
