import { useCallback, useEffect, useRef, useState } from 'react'

/** Loads data for a screen. `key` identifies the request: when it changes, the data is loaded again. */
export function useAsync(load, key = '') {
  const [state, setState] = useState({ key: null, data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  const loadRef = useRef(load)
  useEffect(() => { loadRef.current = load })

  const current = `${key}#${attempt}`
  useEffect(() => {
    let active = true
    loadRef.current().then(
      (data) => active && setState({ key: current, data, error: null }),
      (error) => active && setState({ key: current, data: null, error }),
    )
    return () => { active = false }
  }, [current])

  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  const setData = useCallback((update) => setState((s) => ({ ...s, data: update(s.data) })), [])
  const loading = state.key !== current
  return { data: loading ? null : state.data, error: loading ? null : state.error, loading, reload, setData }
}
