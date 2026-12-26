import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Loader2, Volume2 } from 'lucide-react'
import { Badge, Button, ConfirmDialog, Notice } from '../components/ui'
import VoiceRecorder from '../components/VoiceRecorder'
import { useSession } from '../context/session'
import { clearDrafts, readDrafts, writeDrafts } from '../lib/drafts'
import { ANSWER_TIPS, CATEGORY_LABELS, DIFFICULTY_LABELS, formatDuration, plural, providerLabel } from '../lib/format'
import { interviewAPI } from '../services/api'
import { textToSpeech } from '../services/speech'

const BUSY = {
  evaluating: 'is evaluating your answer and choosing the next question',
  evaluatingLast: 'is evaluating your last answer',
  skipping: 'is choosing the next question',
  reporting: 'is writing your report',
}

/** One question at a time. The server holds the interview, and this screen shows its latest state. */
export default function AiInterviewSession({ initial }) {
  const navigate = useNavigate()
  const { user } = useSession()
  const [interview, setInterview] = useState(initial)
  const [drafts, setDrafts] = useState(() => readDrafts(user.id, initial.id))
  const [phase, setPhase] = useState(null) // null, or a key of BUSY
  const [error, setError] = useState('')
  const [voiceBusy, setVoiceBusy] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const current = interview.questions.at(-1)
  const [elapsed, setElapsed] = useState(current.duration_seconds || 0)
  const heading = useRef(null)

  const { id, question_count: total } = interview
  const earlier = interview.questions.slice(0, -1)
  const draft = drafts[current.id] ?? current.answer_text ?? ''
  const isLast = current.position + 1 >= total
  const allDone = current.evaluation_status === 'done'
  // Still running on the server, for example after this page was reloaded.
  const waiting = !phase && current.evaluation_status === 'pending'
  const busy = phase || (waiting && (isLast ? 'evaluatingLast' : 'evaluating'))
  const blocked = Boolean(busy) || voiceBusy || leaving
  const failure = error || (current.evaluation_status === 'failed' && !busy ? current.evaluation_error : '')
  const words = draft.trim() ? draft.trim().split(/\s+/).length : 0
  const hasAnswer = words > 0 || current.has_audio
  const dirty = !allDone && draft.trim() !== (current.answer_text || '')

  useEffect(() => {
    if (busy || allDone) return undefined
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [busy, allDone])
  useEffect(() => () => textToSpeech.stop(), [])
  useEffect(() => writeDrafts(user.id, id, { [current.id]: draft }, [current]), [user.id, id, draft, current])
  useEffect(() => {
    if (!dirty && !voiceBusy) return undefined
    const warn = (event) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, voiceBusy])

  const show = useCallback((next) => {
    if (next.status === 'completed') {
      clearDrafts(user.id, next.id)
      navigate(`/interviews/${next.id}`, { replace: true })
      return
    }
    setInterview((previous) => {
      if (previous.questions.at(-1).id !== next.questions.at(-1).id) {
        setElapsed(0)
        setSpeaking(false)
        textToSpeech.stop()
        requestAnimationFrame(() => { heading.current?.focus(); window.scrollTo(0, 0) })
      }
      return next
    })
  }, [navigate, user.id])

  useEffect(() => {
    if (!waiting) return undefined
    const timer = setInterval(() => interviewAPI.get(id).then((d) => show(d.interview), () => {}), 3000)
    return () => clearInterval(timer)
  }, [waiting, id, show])

  /** The answer may have arrived even if the reply did not, so look before reporting a failure. */
  const recover = async (err, finishing = false) => {
    setError(err.message)
    if (err.status === 404) return navigate(`/interviews/${id}`, { replace: true })
    try {
      const fresh = (await interviewAPI.get(id)).interview
      const arrived = fresh.questions.length !== interview.questions.length || fresh.questions.at(-1).evaluation_status
      if (fresh.status === 'completed' || (!finishing && arrived)) {
        setError('')
        show(fresh)
      }
    } catch { /* Still unreachable. The first message says so. */ }
    return undefined
  }

  const finish = async () => {
    setConfirming(false)
    setError('')
    setPhase('reporting')
    try { show((await interviewAPI.complete(id)).interview) } catch (err) { await recover(err, true) }
    setPhase(null)
  }

  const submit = async (text) => {
    textToSpeech.stop()
    setSpeaking(false)
    setError('')
    setPhase(isLast ? 'evaluatingLast' : text || current.has_audio ? 'evaluating' : 'skipping')
    try {
      const next = (await interviewAPI.submit(id, current.id, { answer_text: text, duration_seconds: Math.min(elapsed, 7200) })).interview
      show(next)
      if (next.questions.at(-1).evaluation_status === 'done' && next.questions.some((q) => q.status === 'answered')) return await finish()
    } catch (err) { await recover(err) }
    return setPhase(null)
  }

  const leave = async () => {
    if (!dirty) return navigate('/dashboard')
    setLeaving(true)
    try {
      await interviewAPI.answer(id, current.id, { answer_text: draft, duration_seconds: Math.min(elapsed, 7200) })
      clearDrafts(user.id, id)
      return navigate('/dashboard')
    } catch (err) {
      setError(err.message)
      return setLeaving(false)
    }
  }

  const answered = earlier.some((q) => q.status === 'answered')
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-4 px-4">
          <p className="min-w-0 truncate font-medium">{CATEGORY_LABELS[interview.category]} interview <span className="hidden font-normal text-ink-3 sm:inline">· {interview.role} · {providerLabel(interview.evaluator)}</span></p>
          <Button variant="ghost" size="sm" onClick={leave} loading={leaving} disabled={blocked}>Save and exit</Button>
        </div>
        <div className="mx-auto flex max-w-3xl gap-1 px-4 pb-3" role="progressbar" aria-label="Interview progress" aria-valuemin={1} aria-valuemax={total} aria-valuenow={current.position + 1}>
          {Array.from({ length: total }, (_, i) => <span key={i} className={`h-1 flex-1 rounded-full ${i === current.position && !allDone ? 'bg-accent' : i <= current.position ? 'bg-accent/40' : 'bg-line'}`} />)}
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:py-12">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px] text-ink-3">
          <span>Question {current.position + 1} of {total}</span><Badge>{current.topic}</Badge><Badge>{DIFFICULTY_LABELS[current.difficulty]}</Badge>
          {current.kind === 'follow_up' && <Badge tone="accent">Follow-up</Badge>}
          <span role="timer" className="ml-auto tabular-nums" aria-label="Time on this question">{formatDuration(elapsed)}</span>
        </div>
        <h1 ref={heading} tabIndex={-1} className="mt-4 whitespace-pre-line text-2xl font-semibold leading-snug tracking-tight outline-none">{current.text}</h1>
        {textToSpeech.isSupported && (
          <Button variant="ghost" size="sm" icon={Volume2} className="-ml-3 mt-2" disabled={blocked}
            onClick={() => { if (speaking) { textToSpeech.stop(); setSpeaking(false) } else { setSpeaking(true); textToSpeech.speak(current.text, () => setSpeaking(false)) } }}>
            {speaking ? 'Stop reading' : 'Read aloud'}
          </Button>
        )}
        {failure && <Notice tone="bad" className="mt-5">{failure} {allDone ? 'Your answers are saved. Select Finish interview to try again.' : hasAnswer ? 'Your answer is still here, and it has not been scored. You can submit it again.' : ''}</Notice>}
        <label htmlFor="answer" className="mb-1.5 mt-6 block font-medium">Your answer</label>
        <textarea id="answer" rows={10} maxLength={10000} aria-describedby="answer-tip" readOnly={Boolean(busy) || allDone} className="control resize-y py-3 text-[15px] leading-relaxed read-only:opacity-60"
          value={draft} onChange={(e) => setDrafts((d) => ({ ...d, [current.id]: e.target.value }))} />
        <div className="mt-1.5 flex justify-between gap-6 text-[13px] text-ink-3"><p id="answer-tip">{ANSWER_TIPS[current.category]}</p><p className="shrink-0 tabular-nums">{plural(words, 'word')}</p></div>
        {!busy && !allDone && <div className="mt-6 border-t border-line pt-6">
          <VoiceRecorder key={current.id} interviewId={id} question={current} onBusy={setVoiceBusy}
            onChange={(updated) => setInterview((i) => ({ ...i, questions: i.questions.map((q) => (q.id === updated.id ? updated : q)) }))} />
        </div>}
        {earlier.length > 0 && (
          <details className="mt-6 border-t border-line pt-5">
            <summary className="cursor-pointer font-medium">Earlier questions ({earlier.length})</summary>
            <ol className="mt-4 space-y-5">{earlier.map((q) => (
              <li key={q.id}>
                <div className="flex items-start justify-between gap-4"><p className="font-medium">{q.position + 1}. {q.text}</p><Badge>{q.status === 'skipped' ? 'Skipped' : q.answer_text ? 'Evaluated' : 'Recorded'}</Badge></div>
                {q.answer_text && <p className="mt-1.5 whitespace-pre-wrap break-words text-ink-2">{q.answer_text}</p>}
              </li>
            ))}</ol>
            <p className="mt-4 text-[13px] text-ink-3">You will see scores and feedback when the interview ends.</p>
          </details>
        )}
      </main>
      <footer className="sticky bottom-0 border-t border-line bg-surface">
        <div className="mx-auto flex min-h-[61px] max-w-3xl items-center justify-between gap-3 px-4 py-3">
          {busy ? (
            <p role="status" className="flex items-center gap-2.5 text-ink-2"><Loader2 size={16} className="shrink-0 animate-spin" aria-hidden />{providerLabel(interview.evaluator)} {BUSY[busy]}…</p>
          ) : allDone ? <Button className="ml-auto" disabled={leaving} onClick={finish}>Finish interview</Button> : (
            <>
              {answered ? <Button variant="ghost" className="-ml-4" disabled={blocked} onClick={() => setConfirming(true)}>Finish early</Button> : <span />}
              <div className="flex gap-2">
                {!hasAnswer && <Button variant="secondary" disabled={blocked} onClick={() => submit('')}>Skip</Button>}
                <Button disabled={blocked || !hasAnswer} onClick={() => submit(draft)}>Submit answer</Button>
              </div>
            </>
          )}
        </div>
      </footer>
      {confirming && (
        <ConfirmDialog title="Finish this interview now?" confirmLabel="Finish and see report" onConfirm={finish} onCancel={() => setConfirming(false)}>
          {hasAnswer ? 'The answer on screen has not been submitted, so it will not be scored. ' : ''}Your report will cover the questions you have answered so far.
        </ConfirmDialog>
      )}
    </div>
  )
}
