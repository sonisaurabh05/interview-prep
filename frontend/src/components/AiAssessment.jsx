import { useState } from 'react'
import { useAsync } from '../hooks/useAsync'
import { analysisAPI, getCatalog } from '../services/api'
import { Badge, Button, ErrorState, Field, Notice, Panel, ScoreRow } from './ui'
import { providerLabel } from '../lib/format'

export const AssessmentPrivacy = ({ ai }) => (
  <span className="mt-0.5 block text-[13px] text-ink-3">
    Sends your resume text to {ai.label}. We remove email addresses, phone numbers and links first, but your name and employers may remain.
    {ai.free_tier && ' On its free plan, Google may use the text to improve its products.'}
  </span>
)

export const JobDescription = ({ value, onChange }) => (
  <Field label="Job description (optional)" hint="Paste one to be compared with that job. Otherwise the target role is used.">
    {(a) => <textarea {...a} rows={6} maxLength={8000} className="control resize-y py-2.5" value={value} onChange={(e) => onChange(e.target.value)} />}
  </Field>
)

const LEVEL = { strong: ['Strong evidence', 'good'], some: ['Some evidence', 'warn'], listed: ['Only listed', 'neutral'] }
const UNCONFIRMED = ['Not confirmed', 'neutral']  // its quote is not in the resume

function RequestForm({ analysis, onChange, again }) {
  const { data, error, loading, reload } = useAsync(getCatalog)
  const [job, setJob] = useState(analysis.job_description || '')
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  if (loading) return <div className="h-24 animate-pulse rounded-md bg-sunken" />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.ai.enabled) return <p className="text-ink-2">AI assessment is not set up on this server.</p>
  const run = async () => {
    setBusy(true)
    setFailure('')
    try { onChange((await analysisAPI.assess(analysis.id, job)).analysis) } catch (err) { setFailure(err.message) }
    setBusy(false)
  }
  return (
    <div className="space-y-5">
      {failure && <Notice tone="bad">{failure}</Notice>}
      <JobDescription value={job} onChange={setJob} />
      <AssessmentPrivacy ai={data.ai} />
      <div className="flex flex-wrap items-center gap-4">
        <Button loading={busy} onClick={run}>{again ? 'Assess again' : 'Get AI assessment'}</Button>
        {busy && <p role="status" className="text-[13px] text-ink-3">{data.ai.label} is assessing your resume. This can take up to a minute…</p>}
      </div>
    </div>
  )
}

function Result({ r }) {
  return (
    <div className="space-y-6">
      <Notice>{providerLabel(r.method)} ({r.model}) wrote this assessment{r.used_job_description ? ' against the job description you gave' : ' for your target role'}. It is an opinion and can be wrong. It does not change the rule-based scores in the other tabs.</Notice>
      {r.truncated && <Notice tone="warn">Your resume is long, so only its first part was assessed.</Notice>}
      <Panel>
        <div className="grid gap-8 md:grid-cols-[180px_1fr]">
          <div><p className="text-[13px] text-ink-3">Role match, by AI</p><p className="mt-1 text-5xl font-semibold tracking-tight">{r.role_match_score}%</p></div>
          <div className="space-y-6">
            <p className="max-w-prose leading-relaxed">{r.summary}</p>
            <div className="grid gap-6 sm:grid-cols-3"><ScoreRow label="Technical skills" score={r.skills_score} /><ScoreRow label="Experience" score={r.experience_score} /><ScoreRow label="Focus on role" score={r.relevance_score} /></div>
          </div>
        </div>
      </Panel>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Skills shown" flush><ul>{r.technical_skills.map((s) => (
          <li key={s.name} className="border-t border-line px-5 py-3.5 first:border-t-0">
            <span className="flex items-center justify-between gap-4"><span className="font-medium">{s.name}</span><Badge tone={(LEVEL[s.level] || UNCONFIRMED)[1]}>{(LEVEL[s.level] || UNCONFIRMED)[0]}</Badge></span>
            <span className="mt-1 block text-[13px] text-ink-3">{s.evidence ? `“${s.evidence}”` : 'The AI gave no quote that we could find in your resume.'}</span>
          </li>
        ))}</ul></Panel>
        <Panel title="Skills not shown" flush>{r.missing_skills.length ? <ul>{r.missing_skills.map((s) => (
          <li key={s.name} className="border-t border-line px-5 py-3.5 first:border-t-0">
            <span className="flex items-center justify-between gap-4"><span className="font-medium">{s.name}</span><Badge tone={s.importance === 'essential' ? 'bad' : 'neutral'}>{s.importance === 'essential' ? 'Essential' : 'Useful'}</Badge></span>
            <span className="mt-1 block text-[13px] text-ink-2">{s.reason}</span>
          </li>
        ))}</ul> : <p className="px-5 py-4 text-ink-2">Nothing important is missing.</p>}</Panel>
      </div>
      {r.relevant_experience.length > 0 && <Panel title="Relevant experience"><ul className="list-disc space-y-2 pl-5">{r.relevant_experience.map((x) => <li key={x}>{x}</li>)}</ul></Panel>}
      {r.improvements.length > 0 && <Panel title="Suggested improvements"><ol className="list-decimal space-y-3 pl-5">{r.improvements.map((x) => <li key={x.issue}><span className="font-medium">{x.issue}</span> <span className="text-ink-2">{x.suggestion}</span></li>)}</ol></Panel>}
    </div>
  )
}

/** The AI's view of a resume. Kept apart from the keyword and format checks. */
export default function AiAssessment({ analysis: a, onChange, onReload }) {
  return (
    <div className="space-y-6">
      {a.ai_status === 'failed' && <Notice tone="bad">The last assessment did not finish. {a.ai_error || 'It was interrupted. Please try again.'}</Notice>}
      {a.ai_status === 'pending' && <Notice action={<Button size="sm" variant="secondary" onClick={onReload}>Check again</Button>}>Your resume is being assessed.</Notice>}
      {a.ai_result && <Result r={a.ai_result} />}
      {a.ai_status !== 'pending' && <Panel title={a.ai_result ? 'Assess again' : 'AI assessment'}><RequestForm analysis={a} onChange={onChange} again={Boolean(a.ai_result)} /></Panel>}
    </div>
  )
}
