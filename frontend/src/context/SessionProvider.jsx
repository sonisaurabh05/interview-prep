import { useCallback, useEffect, useMemo, useState } from 'react'
import { authAPI, userAPI } from '../services/api'
import { clearAllDrafts } from '../lib/drafts'
import { setSessionExpiredHandler, tokens, tokenUser } from '../services/http'
import { SessionContext } from './session'

const DEFAULTS = { dark_mode: false, compact_sidebar: false, email_notifications: true }

// Tells other tabs that a sign-out was a choice, not an expired session.
const LEFT = 'signed_out'
const leave = () => {
  localStorage.setItem(LEFT, '1')
  tokens.clear()
}

const localSettings = () => ({ ...DEFAULTS, dark_mode: localStorage.getItem('theme') === 'dark' })

/** The signed-in user and their saved preferences. */
export function SessionProvider({ children }) {
  const [status, setStatus] = useState(tokens.access ? 'loading' : 'signed-out') // loading | signed-in | signed-out | error
  const [user, setUser] = useState(null)
  const [settings, setSettings] = useState(localSettings)
  const [expired, setExpired] = useState(false)
  const [leftOnPurpose, setLeftOnPurpose] = useState(false)
  const [attempt, setAttempt] = useState(0)

  const expireSession = useCallback(() => {
    setUser(null)
    setExpired(true)
    setStatus('signed-out')
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', settings.dark_mode)
    localStorage.setItem('theme', settings.dark_mode ? 'dark' : 'light')
  }, [settings.dark_mode])

  useEffect(() => {
    setSessionExpiredHandler(expireSession)
  }, [expireSession])

  // Restore the session after a page load.
  useEffect(() => {
    if (!tokens.access) return undefined
    let active = true
    Promise.all([authAPI.me(), userAPI.settings()]).then(
      ([me, saved]) => {
        if (!active) return
        setUser(me.user)
        setSettings(saved.settings)
        setStatus('signed-in')
      },
      (error) => { if (active && error.status !== 401) setStatus('error') },
    )
    return () => { active = false }
  }, [attempt])

  const endSession = useCallback(() => {
    clearAllDrafts()
    setUser(null)
    setExpired(false)
    setLeftOnPurpose(true)
    setSettings(localSettings())
    setStatus('signed-out')
  }, [])

  // Follow a sign-out or an account switch made in another tab.
  useEffect(() => {
    const follow = (event) => {
      if (event.key !== null && event.key !== 'access_token') return
      if (!tokens.access) {
        if (status === 'signed-out') return
        if (localStorage.getItem(LEFT)) endSession()
        else expireSession() // keeps unsaved answers for when they sign in again
      } else if (status === 'signed-out' || (user && tokenUser(tokens.access) !== user.id)) {
        setUser(null)
        setStatus('loading')
        setAttempt((n) => n + 1)
      }
    }
    window.addEventListener('storage', follow)
    return () => window.removeEventListener('storage', follow)
  }, [status, user, endSession, expireSession])

  const startSession = useCallback(async (auth) => {
    localStorage.removeItem(LEFT)
    tokens.save(auth)
    const saved = await userAPI.settings().catch(() => null)
    if (saved) setSettings(saved.settings)
    setExpired(false)
    setLeftOnPurpose(false)
    setUser(auth.user)
    setStatus('signed-in')
  }, [])

  const value = useMemo(() => ({
    status, user, settings, expired, leftOnPurpose, setUser,
    retry: () => { setStatus('loading'); setAttempt((n) => n + 1) },
    login: async (data) => startSession(await authAPI.login(data)),
    signup: async (data) => startSession(await authAPI.signup(data)),
    logout: () => {
      leave()
      endSession()
    },
    logoutAll: async () => {
      await authAPI.logoutAll()
      leave()
      endSession()
    },
    /** Applies a preference at once, and puts it back if saving fails. */
    updateSettings: async (changes) => {
      const previous = Object.fromEntries(Object.keys(changes).map((key) => [key, settings[key]]))
      setSettings((s) => ({ ...s, ...changes }))
      if (status !== 'signed-in') return
      try {
        await userAPI.updateSettings(changes)
      } catch (error) {
        setSettings((s) => ({ ...s, ...previous }))
        throw error
      }
    },
  }), [status, user, settings, expired, leftOnPurpose, startSession, endSession])

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}
