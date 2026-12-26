import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { Volume2 } from 'lucide-react'
import { Badge, Button, ConfirmDialog, ErrorState, Notice, PageSkeleton } from '../components/ui'
import VoiceRecorder from '../components/VoiceRecorder'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { clearDrafts, readDrafts, writeDrafts } from '../lib/drafts'
import { ANSWER_TIPS as TIPS, CATEGORY_LABELS, DIFFICULTY_LABELS, formatDuration, plural } from '../lib/format'
import { interviewAPI } from '../services/api'
import { textToSpeech } from '../services/speech'
import AiInterviewSession from './AiInterviewSession'

function Session({ interview }) {
  const navigate = useNavigate()
  const { user } = useSession()
  const [questions, setQuestions] = useState(interview.questions)
  const [index, setIndex] = useState(() => Math.max(0, interview.questions.findIndex((q) => q.status === 'pending')))
  const [drafts, setDrafts] = useState(() => {
    const unsaved = readDrafts(user.id, interview.id)
    return Object.fromEntries(interview.questions.map((q) => [q.id, unsaved[q.id] ?? q.answer_text ?? '']))
  })
  const [saving, setSaving] = useState(false)
  const [voiceBusy, setVoiceBusy] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState('')
  const [elapsed, setElapsed] = useState(interview.questions[index].duration_seconds || 0)
  const heading = useRef(null)

  const question = questions[index]
  const draft = drafts[question.id]
  const isLast = index === questions.length - 1
  const words = draft.trim() ? draft.trim().split(/\s+/).length : 0
  const isDirty = (q) => drafts[q.id].trim() !== (q.answer_text || '')
  const dirty = questions.some(isDirty)
  const answered = questions.filter((q) => drafts[q.id].trim() || q.has_audio).length

  useEffect(() => {
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  useEffect(() => () => textToSpeech.stop(), [])
  useEffect(() => writeDrafts(user.id, interview.id, drafts, questions), [user.id, interview.id, drafts, questions])
  useEffect(() => {
    if (!dirty && !voiceBusy) return undefined
    const warn = (event) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, voiceBusy])

  const replace = useCallback((updated) => setQuestions((all) => all.map((q) => (q.id === updated.id ? updated : q))), [])

  /** Saves the question on screen, and any other answer that is still only a draft. */
  const save = async () => {
    for (const q of questions.filter((item) => item.id === question.id || isDirty(item))) {
      const time = q.id === question.id ? { duration_seconds: Math.min(elapsed, 7200) } : {}
      replace((await interviewAPI.answer(interview.id, q.id, { answer_text: drafts[q.id], ...time })).question)
    }
  }
  /** Saves the current answer, then continues. On failure the user stays here with their text. */
  const saveThen = async (next) => {
    setSaving(true)
    setError('')
    try {
      await save()
      await next()
    } catch (err) {
      // Finished or deleted in another tab: show that, because saving can never work here.
      if (err.status === 404 || err.status === 409) {
        navigate(`/interviews/${interview.id}`, { replace: true })
        return
      }
      setConfirming(false)
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }
  const goTo = (target) => {
    textToSpeech.stop()
    setSpeaking(false)
    setIndex(target)
    setElapsed(questions[target].duration_seconds || 0)
    heading.current?.focus()
  }
  const finish = () => saveThen(async () => {
    await interviewAPI.complete(interview.id)
    clearDrafts(user.id, interview.id)
    navigate(`/interviews/${interview.id}`, { replace: true })
  })
  const leave = () => (!dirty ? navigate('/dashboard') : saveThen(() => navigate('/dashboard')))
  const blocked = saving || voiceBusy

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-4 px-4">
          <p className="min-w-0 truncate font-medium">{CATEGORY_LABELS[interview.category]} interview <span className="hidden font-normal text-ink-3 sm:inline">· {interview.role}</span></p>
          <Button variant="ghost" size="sm" onClick={leave} disabled={blocked}>Save and exit</Button>
        </div>
        <div className="mx-auto flex max-w-3xl gap-1 px-4 pb-3" role="progressbar" aria-label="Interview progress" aria-valuemin={1} aria-valuemax={questions.length} aria-valuenow={index + 1}>
          {questions.map((q, i) => <span key={q.id} className={`h-1 flex-1 rounded-full ${i === index ? 'bg-accent' : drafts[q.id].trim() || q.has_audio ? 'bg-accent/40' : 'bg-line'}`} />)}
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:py-12">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px] text-ink-3">
          <span>Question {index + 1} of {questions.length}</span><Badge>{question.topic}</Badge><Badge>{DIFFICULTY_LABELS[question.difficulty]}</Badge>
          <span role="timer" className="ml-auto tabular-nums" aria-label="Time on this question">{formatDuration(elapsed)}</span>
        </div>
        <h1 ref={heading} tabIndex={-1} className="mt-4 text-2xl font-semibold leading-snug tracking-tight outline-none">{question.text}</h1>
        {textToSpeech.isSupported && (
          <Button variant="ghost" size="sm" icon={Volume2} className="-ml-3 mt-2" disabled={voiceBusy}
            onClick={() => { if (speaking) { textToSpeech.stop(); setSpeaking(false) } else { setSpeaking(true); textToSpeech.speak(question.text, () => setSpeaking(false)) } }}>
            {speaking ? 'Stop reading' : 'Read aloud'}
          </Button>
        )}
        {error && <Notice tone="bad" className="mt-5">{error} Your answer is still here.</Notice>}
        <label htmlFor="answer" className="mb-1.5 mt-6 block font-medium">Your answer</label>
        <textarea id="answer" rows={10} maxLength={10000} aria-describedby="answer-tip" className="control resize-y py-3 text-[15px] leading-relaxed"
          value={draft} onChange={(e) => setDrafts((d) => ({ ...d, [question.id]: e.target.value }))} />
        <div className="mt-1.5 flex justify-between gap-6 text-[13px] text-ink-3"><p id="answer-tip">{TIPS[question.category]}</p><p className="shrink-0 tabular-nums">{plural(words, 'word')}</p></div>
        <div className="mt-6 border-t border-line pt-6"><VoiceRecorder key={question.id} interviewId={interview.id} question={question} onChange={replace} onBusy={setVoiceBusy} /></div>
      </main>
      <footer className="sticky bottom-0 border-t border-line bg-surface">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3">
          <Button variant="secondary" disabled={index === 0 || blocked} onClick={() => (!isDirty(question) ? goTo(index - 1) : saveThen(() => goTo(index - 1)))}>Previous</Button>
          {isLast
            ? <Button disabled={blocked || answered === 0} title={answered ? undefined : 'Answer at least one question first'} onClick={() => setConfirming(true)}>Finish interview</Button>
            : <Button loading={saving} disabled={voiceBusy} onClick={() => saveThen(() => goTo(index + 1))}>{draft.trim() || question.has_audio ? 'Save and continue' : 'Skip question'}</Button>}
        </div>
      </footer>
      {confirming && (
        <ConfirmDialog title="Finish this interview?" confirmLabel="Finish and see feedback" busy={saving} onConfirm={finish} onCancel={() => setConfirming(false)}>
          {answered === questions.length ? 'You answered every question.' : `${plural(questions.length - answered, 'question')} without an answer will score zero.`} You cannot change your answers afterwards.
        </ConfirmDialog>
      )}
    </div>
  )
}

export default function InterviewSessionPage() {
  const { id } = useParams()
  const { data, error, loading, reload } = useAsync(() => interviewAPI.get(id), id)
  if (loading) return <main className="mx-auto max-w-3xl px-4 py-12"><PageSkeleton /></main>
  if (error) return <main className="mx-auto max-w-3xl space-y-4 px-4 py-12"><ErrorState error={error} onRetry={reload} /><Button variant="secondary" to="/dashboard">Back to dashboard</Button></main>
  if (data.interview.status === 'completed') return <Navigate to={`/interviews/${id}`} replace />
  return data.interview.mode === 'ai' ? <AiInterviewSession initial={data.interview} /> : <Session interview={data.interview} />
}
