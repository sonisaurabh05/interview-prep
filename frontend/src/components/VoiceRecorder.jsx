import { useEffect, useState } from 'react'
import { Mic, Square, Trash2 } from 'lucide-react'
import { MAX_RECORDING_SECONDS, useRecorder } from '../hooks/useRecorder'
import { formatDuration } from '../lib/format'
import { interviewAPI } from '../services/api'
import { speechToText, textToSpeech } from '../services/speech'
import AudioPlayer from './AudioPlayer'
import { Button, Notice } from './ui'

/** Records a spoken answer and saves it. `onBusy` tells the page when leaving would lose something. */
export default function VoiceRecorder({ interviewId, question, onChange, onBusy }) {
  const [version, setVersion] = useState(0)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [unsaved, setUnsaved] = useState(null) // a recording whose upload failed

  const run = async (action) => {
    setSaving(true)
    setError('')
    try {
      onChange((await action()).question)
      setVersion((v) => v + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }
  const upload = (blob) => {
    setUnsaved(blob)
    return run(async () => {
      const saved = await interviewAPI.saveAudio(interviewId, question.id, blob)
      setUnsaved(null)
      return saved
    })
  }
  const recorder = useRecorder(upload)
  const recording = recorder.status === 'recording'
  const busy = recorder.status !== 'idle' || saving
  // Moving on would lose a recording that has not been saved yet.
  const blocking = busy || unsaved !== null
  useEffect(() => { onBusy(blocking) }, [blocking, onBusy])

  if (!recorder.isSupported) return <p className="text-[13px] text-ink-3">This browser cannot record audio.</p>
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        {recording
          ? <Button variant="danger" size="sm" icon={Square} onClick={recorder.stop}>Stop recording</Button>
          : unsaved && !busy ? (
            <>
              <Button size="sm" onClick={() => upload(unsaved)}>Try again</Button>
              <Button variant="ghost" size="sm" icon={Trash2} onClick={() => { setUnsaved(null); setError('') }}>Discard recording</Button>
            </>
          ) : <Button variant="secondary" size="sm" icon={Mic} loading={busy} onClick={() => { textToSpeech.stop(); recorder.start() }}>{question.has_audio ? 'Record again' : 'Record answer'}</Button>}
        {recording && <span role="timer" className="tabular-nums text-bad">Recording {formatDuration(recorder.seconds)} of {formatDuration(MAX_RECORDING_SECONDS)}</span>}
        {question.has_audio && !blocking && <Button variant="ghost" size="sm" icon={Trash2} onClick={() => run(() => interviewAPI.removeAudio(interviewId, question.id))}>Delete recording</Button>}
      </div>
      {question.has_audio && !recording && <AudioPlayer key={version} interviewId={interviewId} questionId={question.id} />}
      {(error || recorder.error) && <Notice tone="bad">{error || recorder.error}{unsaved && !busy && ' Your recording is not saved yet.'}</Notice>}
      {!speechToText.isSupported && <p className="text-[13px] text-ink-3">Recordings are for listening back. They are not transcribed, so only written answers are evaluated.</p>}
    </div>
  )
}
