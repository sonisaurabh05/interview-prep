import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Check, Download, X } from 'lucide-react'
import AiAssessment from '../components/AiAssessment'
import { Badge, Button, ErrorState, Notice, PageHeader, PageSkeleton, Panel, ScoreRow, Tabs } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { formatDate, plural } from '../lib/format'
import { analysisAPI } from '../services/api'

const TABS = [['overview', 'Overview'], ['ai', 'AI assessment'], ['skills', 'Skills'], ['plan', '7-day plan'], ['questions', 'Questions']].map(([value, label]) => ({ value, label }))
const Checks = ({ title, items }) => (
  <Panel title={title} flush><ul>{items.map((c) => (
    <li key={c.key} className="flex items-center gap-3 border-t border-line px-5 py-3 first:border-t-0">
      {c.passed ? <Check size={16} className="shrink-0 text-good" aria-label="Passed" /> : <X size={16} className="shrink-0 text-bad" aria-label="Needs fixing" />}
      <span className="font-medium">{c.label}</span><span className="ml-auto text-right text-[13px] text-ink-3">{c.detail}</span>
    </li>
  ))}</ul></Panel>
)

function Overview({ a }) {
  return (
    <div className="space-y-6">
      <Panel>
        <div className="grid gap-8 md:grid-cols-[180px_1fr]">
          <div><p className="text-[13px] text-ink-3">Rule-based score</p><p className="mt-1 text-5xl font-semibold tracking-tight">{Math.round(a.overall_score)}%</p></div>
          <div className="grid gap-6 sm:grid-cols-3">
            <ScoreRow label="Keyword match" score={a.keyword_match} detail="Evidence of core skills" />
            <ScoreRow label="ATS readiness" score={a.ats_score} detail="Contact details and headings" />
            <ScoreRow label="Structure" score={a.formatting_score} detail="Length, bullets and results" />
          </div>
        </div>
        {a.method === 'rule_based' && <p className="mt-6 border-t border-line pt-4 text-[13px] text-ink-3">These scores count keywords and check the format. They do not judge your experience.</p>}
      </Panel>
      {a.tips.length > 0 && <Panel title="What to fix"><ol className="list-decimal space-y-2 pl-5">{a.tips.map((t) => <li key={t}>{t}</li>)}</ol></Panel>}
      {a.checks.length > 0 && <div className="grid items-start gap-6 lg:grid-cols-2"><Checks title="ATS readiness" items={a.checks.filter((c) => c.group === 'ats')} /><Checks title="Structure" items={a.checks.filter((c) => c.group === 'structure')} /></div>}
    </div>
  )
}

function Skills({ a }) {
  const state = (s) => (s.user === 0 ? ['Not found', 'bad'] : s.user < s.required ? ['Mentioned once', 'warn'] : ['Well supported', 'good'])
  const measured = a.skills.every((s) => s.mentions != null)
  return (
    <Panel title={`Core skills for ${a.role}`} flush>
      <ul>{a.skills.map((s) => (
        <li key={s.name} className="flex items-center justify-between gap-4 border-t border-line px-5 py-3.5 first:border-t-0">
          <span><span className="block font-medium">{s.name}</span><span className="text-[13px] text-ink-3">{measured ? plural(s.mentions, 'mention') : `${s.user}% against ${s.required}% required`}</span></span>
          {measured && <Badge tone={state(s)[1]}>{state(s)[0]}</Badge>}
        </li>
      ))}</ul>
      {measured && <p className="border-t border-line px-5 py-3 text-[13px] text-ink-3">We count mentions of each skill and its related tools. This shows what your resume says, not how skilled you are.</p>}
    </Panel>
  )
}

function Plan({ a }) {
  const [progress, setProgress] = useState(() => a.plan.map((_, i) => Boolean(a.plan_progress[i])))
  const [error, setError] = useState('')
  const toggle = async (index, value) => {
    const set = (v) => setProgress((p) => p.map((d, i) => (i === index ? v : d)))
    setError('')
    set(value)
    try { await analysisAPI.setPlanDay(a.id, index, value) } catch (err) { set(!value); setError(err.message) }
  }
  return (
    <Panel title="7-day preparation plan" flush action={<span className="text-[13px] text-ink-3">{progress.filter(Boolean).length} of {plural(a.plan.length, 'day')} done</span>}>
      {error && <Notice tone="bad" className="m-4">{error}</Notice>}
      <ul>{a.plan.map((d, i) => (
        <li key={d.day} className="border-t border-line first:border-t-0">
          <label className="flex cursor-pointer items-start gap-4 px-5 py-4 hover:bg-sunken/60">
            <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 accent-accent" checked={progress[i]} onChange={(e) => toggle(i, e.target.checked)} />
            <span className={progress[i] ? 'text-ink-3' : ''}><span className="block font-medium">Day {d.day}: {d.focus}</span><span className="text-ink-2">{d.tasks}</span></span>
          </label>
        </li>
      ))}</ul>
    </Panel>
  )
}

const QuestionPanel = ({ title, items, to }) => (
  <Panel title={title} action={<Button size="sm" variant="secondary" to={to}>Practise</Button>}><ol className="list-decimal space-y-3 pl-5">{items.map((q) => <li key={q}>{q}</li>)}</ol></Panel>
)

export default function ResumeResultPage() {
  const { id } = useParams()
  const { data, error, loading, reload, setData } = useAsync(() => analysisAPI.get(id), id)
  const [chosenTab, setTab] = useState(null)
  const [download, setDownload] = useState({ busy: false, error: '' })
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const a = data.analysis
  const tab = chosenTab || (a.ai_status ? 'ai' : 'overview') // open on the AI result if one was asked for

  const save = async () => {
    setDownload({ busy: true, error: '' })
    try {
      const url = URL.createObjectURL(await analysisAPI.report(id))
      Object.assign(document.createElement('a'), { href: url, download: `interview-prep-report-${id}.pdf` }).click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setDownload({ busy: false, error: '' })
    } catch (err) { setDownload({ busy: false, error: err.message }) }
  }
  const practise = (category) => `/interviews/new?${new URLSearchParams({ role: a.role, category })}`

  return (
    <>
      <PageHeader title={a.role} description={`${a.filename} · ${formatDate(a.created_at)}`}>
        <Button variant="secondary" icon={Download} loading={download.busy} onClick={save}>Download PDF</Button><Button to="/resume">Check another</Button>
      </PageHeader>
      {download.error && <Notice tone="bad" className="mb-5">{download.error}</Notice>}
      {a.method === 'simulated' && <Notice tone="warn" className="mb-5" action={<Button size="sm" variant="secondary" to="/resume">Upload again</Button>}>An earlier version of this app made up these scores, so they do not reflect your resume. Upload it again for a real check.</Notice>}
      <Tabs tabs={TABS} value={tab} onChange={setTab} />
      {tab === 'overview' && <Overview a={a} />}
      {tab === 'ai' && <AiAssessment analysis={a} onReload={reload} onChange={(analysis) => { setTab('ai'); setData(() => ({ analysis })) }} />}
      {tab === 'skills' && <Skills a={a} />}
      {tab === 'plan' && <Plan a={a} />}
      {tab === 'questions' && <div className="grid items-start gap-6 lg:grid-cols-2"><QuestionPanel title="Technical" items={a.technical_questions} to={practise('technical')} /><QuestionPanel title="HR" items={a.hr_questions} to={practise('hr')} /></div>}
    </>
  )
}
