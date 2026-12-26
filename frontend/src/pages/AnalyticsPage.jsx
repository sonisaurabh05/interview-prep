import { useState } from 'react'
import Recommendations from '../components/Recommendations'
import TrendChart from '../components/TrendChart'
import { Button, EmptyState, ErrorState, Field, PageHeader, PageSkeleton, Panel, ScoreBadge, ScoreRow, Select, Stats } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { CATEGORY_LABELS, MODE_LABELS, formatDate, plural, signed } from '../lib/format'
import { interviewAPI, progressAPI } from '../services/api'

function Comparison({ trend }) {
  const newest = [...trend].reverse()
  const [ids, setIds] = useState([newest[1].id, newest[0].id])
  const { data, error, loading, reload } = useAsync(() => Promise.all(ids.map(interviewAPI.get)), ids.join())
  const pick = (slot, label) => (
    <Field label={label}>{(a) => (
      <Select {...a} value={ids[slot]} onChange={(e) => setIds((v) => v.map((id, i) => (i === slot ? Number(e.target.value) : id)))}>
        {newest.map((t) => <option key={t.id} value={t.id}>{formatDate(t.date)}, {CATEGORY_LABELS[t.category]}, {t.score}%</option>)}
      </Select>
    )}</Field>
  )
  const rows = () => {
    const [a, b] = data.map((d) => d.interview)
    const labels = { ...a.dimension_scores, ...b.dimension_scores }
    return [['Overall', a.overall_score, b.overall_score], ...Object.entries(labels).map(([key, d]) => [d.label, a.dimension_scores[key]?.score, b.dimension_scores[key]?.score])]
      .filter(([, x, y]) => x != null || y != null)
  }
  const show = (v) => (v == null ? '–' : `${Math.round(v)}%`)
  return (
    <Panel title="Compare interviews">
      <div className="grid gap-4 sm:grid-cols-2">{pick(0, 'Earlier interview')}{pick(1, 'Later interview')}</div>
      <div className="mt-5 min-h-[180px]">
        {error ? <ErrorState error={error} onRetry={reload} /> : loading ? <div className="h-44 animate-pulse rounded-md bg-sunken" /> : (
          <table className="w-full text-left">
            <thead className="text-[13px] text-ink-3"><tr><th className="pb-2 font-medium">Measure</th><th className="pb-2 text-right font-medium">Earlier</th><th className="pb-2 text-right font-medium">Later</th><th className="pb-2 text-right font-medium">Change</th></tr></thead>
            <tbody className="tabular-nums">{rows().map(([label, x, y]) => (
              <tr key={label} className="border-t border-line"><th scope="row" className="py-2.5 font-medium">{label}</th><td className="text-right">{show(x)}</td><td className="text-right">{show(y)}</td><td className="text-right text-ink-2">{x == null || y == null ? '–' : signed(Math.round(y) - Math.round(x))}</td></tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </Panel>
  )
}

const TopicList = ({ topics, empty }) => topics.length
  ? <ul className="space-y-3">{topics.map((t) => <li key={t.topic} className="flex items-center justify-between gap-4"><span><span className="block font-medium">{t.topic}</span><span className="text-[13px] text-ink-3">{plural(t.answers, 'question')}</span></span><ScoreBadge score={t.average} /></li>)}</ul>
  : <p className="text-ink-2">{empty}</p>

export default function AnalyticsPage() {
  const [chosen, setChosen] = useState('')
  const { data, error, loading, reload } = useAsync(() => progressAPI.get(chosen), chosen)
  const [category, setCategory] = useState('')
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const { totals, trend, categories, dimensions } = data
  const both = data.mode_counts.ai > 0 && data.mode_counts.bank > 0
  const header = (
    <PageHeader title="Analytics" description={data.mode === 'ai' ? 'Based on your AI interviews.' : 'Based on your question bank interviews, which are scored by simple rules.'}>
      {both && (
        <Select aria-label="Interviews to analyse" className="!w-48" value={data.mode} onChange={(e) => { setChosen(e.target.value); setCategory('') }}>
          {Object.entries(MODE_LABELS).map(([value, label]) => <option key={value} value={value}>{label} ({data.mode_counts[value]})</option>)}
        </Select>
      )}
    </PageHeader>
  )
  if (!trend.length) return <>{header}<Panel><EmptyState title="Nothing to analyse yet" action={<Button to="/interviews/new">Start interview</Button>}>Complete an interview with written answers to see trends, strengths and weak spots.</EmptyState></Panel></>
  const points = category ? trend.filter((t) => t.category === category) : trend

  return (
    <>
      {header}
      <div className="space-y-6">
        <Stats items={[
          { label: 'Average score', value: `${totals.average_score}%` }, { label: 'Best score', value: `${totals.best_score}%` },
          { label: 'Recent change', value: totals.change == null ? '–' : `${signed(totals.change)} pts`, note: totals.change == null ? 'Needs two scored interviews' : 'Latest against earlier' },
          { label: 'Interviews', value: totals.interviews },
        ]} />
        <Panel title="Score trend" action={
          <Select aria-label="Interview type" className="!h-9 !w-44" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All types</option>{categories.map((c) => <option key={c.category} value={c.category}>{c.label}</option>)}
          </Select>}><TrendChart points={points} /></Panel>
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Strongest topics"><TopicList topics={data.strengths} empty="No topic averages 75% or more yet." /></Panel>
          <Panel title="Weakest topics"><TopicList topics={data.weaknesses} empty="No topic averages below 60%." /></Panel>
          <Panel title="By interview type"><div className="space-y-5">{categories.map((c) => <ScoreRow key={c.category} label={c.label} score={c.average} detail={plural(c.interviews, 'interview')} />)}</div></Panel>
          <Panel title="By skill"><div className="space-y-5">{dimensions.map((d) => <ScoreRow key={d.key} label={d.label} score={d.average} detail={d.average == null ? 'Simple rules cannot judge this. Take an AI interview.' : undefined} />)}</div></Panel>
        </div>
        {trend.length > 1 && <Comparison trend={trend} />}
        <Panel title="What to work on"><Recommendations items={data.recommendations} /></Panel>
      </div>
    </>
  )
}
