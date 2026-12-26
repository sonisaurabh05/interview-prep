import { useCallback, useEffect, useRef, useState } from 'react'

const MIME_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
export const MAX_RECORDING_SECONDS = 300

const MESSAGES = {
  NotAllowedError: 'Microphone access is blocked. Allow it in your browser settings, then try again.',
  NotFoundError: 'No microphone was found.',
  NotReadableError: 'Your microphone is in use by another app.',
}

/** Records from the microphone and hands the finished recording to `onRecorded`. */
export function useRecorder(onRecorded) {
  const [status, setStatus] = useState('idle') // idle | requesting | recording
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const recorder = useRef(null)
  const mounted = useRef(true)
  const callback = useRef(onRecorded)
  useEffect(() => { callback.current = onRecorded })

  const isSupported = typeof MediaRecorder !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia)

  const stop = useCallback(() => {
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }, [])

  const start = useCallback(async () => {
    setError('')
    setSeconds(0)
    setStatus('requesting')
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (!mounted.current) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }
      const mimeType = MIME_TYPES.find((type) => MediaRecorder.isTypeSupported(type))
      const active = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      const chunks = []
      active.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data) }
      active.onstop = () => {
        stream.getTracks().forEach((track) => track.stop()) // turns the microphone light off
        if (!mounted.current) return
        setStatus('idle')
        const blob = new Blob(chunks, { type: active.mimeType })
        if (blob.size) callback.current(blob)
        else setError('Nothing was recorded. Please try again.')
      }
      active.onerror = () => {
        if (mounted.current) setError('Recording stopped unexpectedly. What was captured so far is kept.')
        if (active.state !== 'inactive') active.stop()
      }
      active.start()
      recorder.current = active
      setStatus('recording')
    } catch (err) {
      stream?.getTracks().forEach((track) => track.stop())
      if (!mounted.current) return
      setStatus('idle')
      setError(MESSAGES[err.name] || 'Recording could not start.')
    }
  }, [])

  useEffect(() => {
    if (status !== 'recording') return undefined
    const started = Date.now()
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - started) / 1000)
      setSeconds(elapsed)
      if (elapsed >= MAX_RECORDING_SECONDS) stop()
    }, 250)
    return () => clearInterval(timer)
  }, [status, stop])

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      stop()
    }
  }, [stop])

  return { status, seconds, error, isSupported, start, stop }
}
