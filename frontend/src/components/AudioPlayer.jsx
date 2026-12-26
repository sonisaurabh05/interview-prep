import { useEffect, useState } from 'react'
import { interviewAPI } from '../services/api'

/** Plays a saved recording. It needs the auth header, so it is fetched rather than linked. */
/** Chrome's recordings do not state their length. Seeking past the end makes it work it out. */
function findDuration({ currentTarget: audio }) {
  if (Number.isFinite(audio.duration)) return
  audio.addEventListener('timeupdate', () => { audio.currentTime = 0 }, { once: true })
  audio.currentTime = Number.MAX_SAFE_INTEGER
}

export default function AudioPlayer({ interviewId, questionId }) {
  const [url, setUrl] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    let objectUrl
    interviewAPI.audio(interviewId, questionId).then(
      (blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      },
      (err) => active && setError(err.message),
    )
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [interviewId, questionId])
  if (error) return <p className="text-[13px] text-bad">Recording unavailable: {error}</p>
  return url ? <audio controls src={url} onLoadedMetadata={findDuration} onError={() => setError('this browser cannot play it.')} className="h-10 w-full max-w-md" aria-label="Your recorded answer" /> : <div className="h-10 w-full max-w-md animate-pulse rounded-md bg-sunken" />
}
