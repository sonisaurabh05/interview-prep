import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Check } from 'lucide-react'
import InterviewRow from '../components/InterviewRow'
import Recommendations from '../components/Recommendations'
import TrendChart from '../components/TrendChart'
import { Button, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, Panel, ScoreBadge, Stats } from '../components/ui'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { CATEGORY_LABELS, plural, signed } from '../lib/format'
import { analysisAPI, progressAPI } from '../services/api'

function ResumePanel({ resume }) {
  const [progress, setProgress] = useState(resume.plan_progress)
  const [error, setError] = useState('')
  const next = progress.indexOf(false)

  const toggle = async (index) => {
    const value = !progress[index]
    const set = (v) => setProgress((p) => p.map((d, i) => (i === index ? v : d)))
    setError('')
    set(value)
    try {
      await analysisAPI.setPlanDay(resume.id, index, value)
    } catch (err) {
      set(!value)
      setError(err.message)
    }
  }

  return (
    <Panel title="Resume and 7-day plan" action={<Link className="link" to={`/resume/${resume.id}`}>Open</Link>}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{resume.role}</p>
        {resume.method === 'simulated' ? <span className="text-[13px] text-ink-3">Placeholder scores. Upload again.</span> : <ScoreBadge score={resume.overall_score} />}
      </div>
      <div className="mt-4 flex gap-1.5">
        {progress.map((done, i) => (
          <button key={i} type="button" aria-pressed={done} aria-label={`Day ${i + 1}: ${resume.plan[i].focus}`} title={resume.plan[i].focus} onClick={() => toggle(i)}
            className={`flex h-9 flex-1 items-center justify-center rounded-md border font-medium transition-colors ${done ? 'border-transparent bg-good-soft text-good' : 'border-line-strong/60 text-ink-2 hover:bg-sunken'}`}>
            {done ? <Check size={16} aria-hidden /> : i + 1}
          </button>
        ))}
      </div>
      <p className="mt-3 text-[13px] text-ink-2">{next === -1 ? 'You have finished every day of your plan.' : `Next, day ${next + 1}: ${resume.plan[next].focus}`}</p>
      {error && <Notice tone="bad" className="mt-3">{error}</Notice>}
    </Panel>
  )
}

export default function DashboardPage() {
  const { user } = useSession()
  const { data, error, loading, reload } = useAsync(progressAPI.dashboard)
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const { totals, trend, recent_interviews: recent, unfinished_interview: unfinished, resume } = data
  return (
    <>
      <PageHeader title={`Hello, ${user.full_name.split(' ')[0]}`} description={totals.interviews ? 'Here is how your preparation is going.' : 'Take your first interview to start tracking progress.'}>
        <Button to="/interviews/new">Start interview</Button>
      </PageHeader>
      <div className="space-y-6">
        {unfinished && (
          <Notice action={<Button size="sm" variant="secondary" to={`/interviews/${unfinished.id}/session`}>Continue</Button>}>
            You have an unfinished {CATEGORY_LABELS[unfinished.category]} interview, with {unfinished.answered_count} of {unfinished.question_count} questions answered.
          </Notice>
        )}
        {totals.interviews > 0 ? (
          <>
            <Stats items={[
              { label: 'Interviews completed', value: totals.interviews },
              { label: 'Average score', value: totals.average_score == null ? '–' : `${totals.average_score}%` },
              { label: 'Recent change', value: totals.change == null ? '–' : `${signed(totals.change)} pts`, note: totals.change == null ? 'Needs two scored interviews' : 'Latest against earlier' },
              { label: 'Questions answered', value: totals.questions_answered },
            ]} />
            {data.mode_counts.ai > 0 && data.mode_counts.bank > 0 && <p className="!mt-3 text-[13px] text-ink-3">These figures cover your {plural(data.mode_counts.ai, 'AI interview')}. Your {plural(data.mode_counts.bank, 'question bank interview')} {data.mode_counts.bank === 1 ? 'is' : 'are'} scored differently, and can be found in <Link className="link" to="/analytics">Analytics</Link>.</p>}
            <div className="grid gap-6 lg:grid-cols-[1.7fr_1fr]">
              <Panel title="Interview scores" action={<Link className="link" to="/analytics">Analytics</Link>}>
                {trend.length ? <TrendChart points={trend} /> : <p className="text-ink-2">Written answers are needed for a score.</p>}
              </Panel>
              <Panel title="What to work on"><Recommendations items={data.recommendations} /></Panel>
            </div>
            <Panel title="Recent interviews" flush action={<Link className="link" to="/history">View all</Link>}>
              <ul>{recent.map((i) => <InterviewRow key={i.id} interview={i} />)}</ul>
            </Panel>
          </>
        ) : (
          <Panel><EmptyState title="No completed interviews yet" action={<Button to="/interviews/new">Set up an interview</Button>}>Answer a few questions for your role. You will see your scores, trends and suggestions here.</EmptyState></Panel>
        )}
        {resume ? <ResumePanel key={resume.id} resume={resume} /> : (
          <Panel title="Resume check">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <p className="max-w-lg text-ink-2">Upload your resume to see which skills it shows for your role, and get a 7-day preparation plan.</p>
              <Button variant="secondary" to="/resume">Upload resume</Button>
            </div>
          </Panel>
        )}
      </div>
    </>
  )
}
