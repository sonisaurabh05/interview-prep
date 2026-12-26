import { useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import AudioPlayer from '../components/AudioPlayer'
import { Badge, Button, ErrorState, Notice, PageHeader, PageSkeleton, Panel, ScoreBadge, ScoreRow } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { CATEGORY_LABELS, DIFFICULTY_LABELS, formatDate, formatDuration, plural, providerLabel, signed } from '../lib/format'
import { interviewAPI } from '../services/api'

const READINESS = { ready: ['Ready for a real interview', 'good'], nearly_ready: ['Nearly ready', 'warn'], not_ready: ['Not ready yet', 'bad'] }

/** A button for an AI step that failed. The step's own message is shown if it fails again. */
function Retry({ label, action, onDone }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async () => {
    setBusy(true)
    setError('')
    try { onDone((await action()).interview) } catch (err) { setError(err.message) }
    setBusy(false)
  }
  return <>{error && <span className="text-[13px]">{error}</span>}<Button size="sm" variant="secondary" loading={busy} onClick={run}>{label}</Button></>
}

function Report({ interview: i, onChange, onReload }) {
  const r = i.report
  if (i.report_status === 'pending') return <Notice action={<Button size="sm" variant="secondary" onClick={onReload}>Check again</Button>}>Your report is being written.</Notice>
  // A report cannot be written while an answer has no evaluation, or without any written answer.
  const waiting = i.questions.some((q) => q.evaluation_status === 'failed') || !i.questions.some((q) => q.answer_text)
  if (!r) return <Notice tone="warn" action={!waiting && <Retry label="Write report" action={() => interviewAPI.writeReport(i.id)} onDone={onChange} />}>There is no report yet. {i.report_error}</Notice>
  return (
    <Panel title="Interview report" action={<Badge tone={READINESS[r.readiness][1]}>{READINESS[r.readiness][0]}</Badge>}>
      <div className="space-y-6">
        <p className="max-w-prose leading-relaxed">{r.summary}</p>
        <div className="grid gap-6 md:grid-cols-2"><List title="Strengths" items={r.strengths} /><List title="Weaknesses" items={r.weaknesses} /></div>
        <div className="grid gap-6 md:grid-cols-2">
          {r.study_topics.length > 0 && <div><h4 className="font-medium">Study next</h4><ol className="mt-1.5 list-decimal space-y-1 pl-5 text-ink-2">{r.study_topics.map((t) => <li key={t.topic}><span className="font-medium text-ink">{t.topic}.</span> {t.reason}</li>)}</ol></div>}
          <List title="This week" items={r.next_steps} />
        </div>
      </div>
    </Panel>
  )
}

function AiFeedback({ evaluation: e }) {
  return (
    <>
      <div className="grid gap-x-10 gap-y-5 sm:grid-cols-2">{e.dimensions.map((d) => <ScoreRow key={d.key} label={d.label} score={d.score} />)}</div>
      <div><h4 className="font-medium">Assessment</h4><p className="mt-1.5 max-w-prose text-ink-2">{e.accuracy_note}</p></div>
      <div className="grid gap-6 md:grid-cols-2"><List title="Strengths" items={e.strengths} /><List title="Weaknesses" items={e.weaknesses} /></div>
      <div className="grid gap-6 md:grid-cols-2"><List title="Missing concepts" items={e.missing_concepts} /><List title="How to improve" items={e.improvements} /></div>
      <div className="rounded-md bg-sunken px-4 py-3"><h4 className="font-medium">A stronger answer</h4><p className="mt-1.5 max-w-prose whitespace-pre-line text-ink-2">{e.sample_answer}</p></div>
    </>
  )
}

const List = ({ title, items }) => items.length > 0 && (
  <div><h4 className="font-medium">{title}</h4><ul className="mt-1.5 list-disc space-y-1 pl-5 text-ink-2">{items.map((item) => <li key={item}>{item}</li>)}</ul></div>
)

function QuestionResult({ interviewId, question: q, open, onChange }) {
  const e = q.evaluation
  // Decided once, so a question does not fold away when its retry succeeds.
  const [startOpen] = useState(open || q.evaluation_status === 'failed')
  return (
    <details open={startOpen} className="group border-t border-line first:border-t-0">
      <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-4 hover:bg-sunken/60 focus-visible:-outline-offset-2 [&::-webkit-details-marker]:hidden">
        <span className="min-w-0 flex-1 basis-72"><span className="mr-2 text-ink-3">{q.position + 1}.</span><span className="font-medium">{q.text}</span></span>
        <span className="flex items-center gap-2">{q.kind === 'follow_up' && <Badge>Follow-up</Badge>}{q.status === 'skipped' ? <Badge>{q.score == null ? 'Skipped' : 'Skipped · 0%'}</Badge> : q.evaluation_status === 'failed' ? <Badge tone="warn">Not evaluated</Badge> : <ScoreBadge score={q.score} />}</span>
      </summary>
      <div className="space-y-6 px-5 pb-6">
        {q.answer_text && <blockquote className="whitespace-pre-wrap break-words border-l-2 border-line pl-4 text-ink-2">{q.answer_text}</blockquote>}
        {q.has_audio && <AudioPlayer interviewId={interviewId} questionId={q.id} />}
        {q.duration_seconds > 0 && <p className="text-[13px] text-ink-3">Time taken: {formatDuration(q.duration_seconds)}</p>}
        {q.evaluation_status === 'pending' && <Notice>This answer is being evaluated. Reload the page in a moment.</Notice>}
        {q.evaluation_status === 'failed' && <Notice tone="warn" action={<Retry label="Evaluate again" action={() => interviewAPI.evaluate(interviewId, q.id)} onDone={onChange} />}>This answer has no score. {q.evaluation_error}</Notice>}
        {!e && !['failed', 'pending'].includes(q.evaluation_status) && <p className="text-ink-2">{q.status === 'skipped' ? 'You skipped this question.' : 'This answer was recorded but not written, so it could not be scored.'}</p>}
        {e && e.sample_answer && <AiFeedback evaluation={e} />}
        {e && !e.sample_answer && (
          <>
            <div className="grid gap-x-10 gap-y-5 sm:grid-cols-2">{e.dimensions.map((d) => <ScoreRow key={d.key} label={d.label} score={d.score} detail={d.summary} />)}</div>
            {e.concepts_covered.length + e.concepts_missed.length > 0 && (
              <div>
                <h4 className="font-medium">Key concepts</h4>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {e.concepts_covered.map((c) => <li key={c}><Badge tone="good">✓ {c}</Badge></li>)}
                  {e.concepts_missed.map((c) => <li key={c}><Badge>Not mentioned: {c}</Badge></li>)}
                </ul>
              </div>
            )}
            <List title="What worked" items={e.strengths} /><List title="What to improve" items={e.improvements} />
          </>
        )}
      </div>
    </details>
  )
}

export default function InterviewResultPage() {
  const { id } = useParams()
  const { data, error, loading, reload, setData } = useAsync(() => interviewAPI.get(id), id)
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const i = data.interview
  if (i.status !== 'completed') return <Navigate to={`/interviews/${id}/session`} replace />
  const dimensions = Object.entries(i.dimension_scores || {})
  const first = i.questions.find((q) => q.evaluation || q.evaluation_status === 'failed')
  const isAi = i.mode === 'ai'
  const change = (interview) => setData(() => ({ interview }))

  return (
    <>
      <PageHeader title={`${CATEGORY_LABELS[i.category]} interview`} description={`${i.role} · ${DIFFICULTY_LABELS[i.difficulty]} · ${formatDate(i.completed_at)}`}>
        <Button variant="secondary" to="/history">History</Button>
        <Button to={`/interviews/new?${new URLSearchParams({ role: i.role, category: i.category })}`}>Practise again</Button>
      </PageHeader>
      <div className="space-y-6">
        {isAi && <Notice>{providerLabel(i.evaluator)} evaluated these answers. AI makes mistakes, so check anything that surprises you.</Notice>}
        {!isAi && <Notice>These scores come from fixed rules, not AI. They look at the ideas you mentioned and how you expressed them, not at whether your answer is correct.</Notice>}
        <Panel>
          <div className="grid gap-8 md:grid-cols-[220px_1fr]">
            <div>
              <p className="text-[13px] text-ink-3">Overall score</p>
              <p className="mt-1 text-5xl font-semibold tracking-tight">{i.overall_score == null ? '–' : `${Math.round(i.overall_score)}%`}</p>
              <div className="mt-3"><ScoreBadge score={i.overall_score} /></div>
              {isAi && i.overall_score == null && i.questions.some((q) => q.evaluation_status === 'failed') && <p className="mt-3 text-[13px] text-ink-2">There is no overall score until every written answer is evaluated.</p>}
              <p className="mt-4 text-[13px] text-ink-2">{i.answered_count} of {plural(i.question_count, 'question')} answered</p>
              {i.comparison && <p className="mt-1 text-[13px] text-ink-2">{signed(i.comparison.change)} points against <Link className="link" to={`/interviews/${i.comparison.previous_id}`}>your last one like this</Link></p>}
            </div>
            {dimensions.length ? <div className="grid content-start gap-x-10 gap-y-5 sm:grid-cols-2">{dimensions.map(([key, d]) => <ScoreRow key={key} label={d.label} score={d.score} />)}</div>
              : isAi && i.questions.some((q) => q.answer_text) ? <p className="text-ink-2">Your answers are saved but not evaluated yet. Use “Evaluate again” below.</p>
              : i.questions.every((q) => q.status === 'skipped') ? <p className="text-ink-2">You skipped every question, so there is nothing to score.</p>
              : <p className="text-ink-2">You recorded your answers without writing them. Recordings cannot be scored yet, but you can listen back below.</p>}
          </div>
        </Panel>
        {isAi && <Report interview={i} onChange={change} onReload={reload} />}
        <Panel title="Question by question" flush>{i.questions.map((q) => <QuestionResult key={q.id} interviewId={i.id} question={q} open={q.id === first?.id} onChange={change} />)}</Panel>
      </div>
    </>
  )
}
