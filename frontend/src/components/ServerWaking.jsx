import { useEffect, useState } from 'react'
import { API_BASE_URL } from '../services/http'

/**
 * Free hosting stops the server when nobody uses it. This wakes it as soon as any page opens,
 * and explains the wait. A server that is already running answers before the message would appear.
 */
export default function ServerWaking() {
  const [waiting, setWaiting] = useState(false)
  useEffect(() => {
    const abort = new AbortController()
    const timer = setTimeout(() => setWaiting(true), 3000)
    fetch(`${API_BASE_URL}/health`, { signal: abort.signal })
      .catch(() => {})  // the page itself reports a server that cannot be reached
      .finally(() => { clearTimeout(timer); setWaiting(false) })
    return () => { clearTimeout(timer); abort.abort() }
  }, [])
  return (
    <div role="status" className="fixed inset-x-0 bottom-4 z-50 flex justify-center px-4 pointer-events-none">
      {waiting && (
        <p className="rounded-lg border border-line bg-surface px-4 py-2 text-sm text-ink shadow-lg">
          The server is starting. The first visit can take about a minute.
        </p>
      )}
    </div>
  )
}
