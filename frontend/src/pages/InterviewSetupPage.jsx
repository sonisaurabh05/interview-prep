import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Button, ErrorState, Field, Notice, PageHeader, PageSkeleton, Panel, Segmented, Select } from '../components/ui'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { plural } from '../lib/format'
import { getCatalog, interviewAPI } from '../services/api'

const DESCRIPTIONS = {
  technical: 'Core knowledge for the role',
  hr: 'Motivation, goals and fit',
  behavioral: 'Stories from your own experience',
  coding: 'Explain how you would solve a problem',
  system_design: 'Design a system and defend your choices',
}
const SUGGESTED = { entry: 'easy', mid: 'medium', senior: 'hard' }
const MODES = [{ value: 'ai', label: 'AI interviewer' }, { value: 'bank', label: 'Question bank' }]
const COUNTS = [3, 5, 8].map((n) => ({ value: n, label: `${n}` }))

function SetupForm({ catalog }) {
  const { user } = useSession()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [form, setForm] = useState(() => {
    const role = catalog.roles.find((r) => r.name === (params.get('role') || user.target_role)) || catalog.roles[0]
    const wanted = params.get('category')
    return { role: role.name, category: role.question_counts[wanted] ? wanted : 'technical', experience_level: 'entry', difficulty: 'easy', tech_stack: [], question_count: 5 }
  })
  const { enabled, label: provider, free_tier: freeTier } = catalog.ai
  const [mode, setMode] = useState(enabled ? 'ai' : 'bank')
  const isAi = mode === 'ai'
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const role = catalog.roles.find((r) => r.name === form.role)
  const available = role.question_counts[form.category]
  const usesStack = ['technical', 'coding'].includes(form.category) && role.tech_stack.length > 0
  const total = isAi ? form.question_count : Math.min(form.question_count, available)
  const set = (changes) => setForm((f) => ({ ...f, ...changes }))

  const chooseRole = (name) => {
    const next = catalog.roles.find((r) => r.name === name)
    set({ role: name, tech_stack: [], category: next.question_counts[form.category] ? form.category : 'technical' })
  }

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { interview } = await interviewAPI.create({ ...form, mode, tech_stack: usesStack ? form.tech_stack : [] })
      navigate(`/interviews/${interview.id}/session`)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-6">
      {error && <Notice tone="bad">{error}</Notice>}
      <Panel>
        {enabled ? (
          <>
            <Segmented legend="Interviewer" options={MODES} value={mode} onChange={setMode} />
            <p className="mt-2 text-[13px] text-ink-3">{isAi
              ? `${provider} writes each question, adapts to your answers and evaluates them. Your answers are sent to ${provider}.${freeTier ? ' On its free plan, Google may use them to improve its products, so leave out private details.' : ''}`
              : 'Fixed questions, scored by simple rules that cannot tell whether an answer is correct. Nothing leaves this server.'}</p>
          </>
        ) : <p className="text-ink-2">AI interviews are not set up on this server. This interview uses fixed questions, scored by simple rules that cannot tell whether an answer is correct.</p>}
      </Panel>
      <Panel>
        <div className="space-y-6">
          <Field label="Job role">{(a) => <Select {...a} value={form.role} onChange={(e) => chooseRole(e.target.value)}>{catalog.roles.map((r) => <option key={r.name}>{r.name}</option>)}</Select>}</Field>
          <fieldset>
            <legend className="mb-1.5 font-medium">Interview type</legend>
            <div className="divide-y divide-line overflow-hidden rounded-md border border-line-strong/60">
              {catalog.categories.map(({ value, label }) => {
                const count = role.question_counts[value]
                return (
                  <label key={value} className={`flex items-center gap-3 px-4 py-3 ${count ? 'cursor-pointer hover:bg-sunken/60' : 'cursor-not-allowed text-ink-3'} ${form.category === value ? 'bg-accent-soft hover:bg-accent-soft' : ''}`}>
                    <input type="radio" name="category" className="h-4 w-4 shrink-0 accent-accent" checked={form.category === value} disabled={!count} onChange={() => set({ category: value })} />
                    <span className="min-w-0 flex-1"><span className="font-medium">{label}</span><span className="block text-[13px] text-ink-3">{DESCRIPTIONS[value]}</span></span>
                    <span className="shrink-0 text-[13px] text-ink-3">{!count ? 'Not for this role' : isAi ? '' : plural(count, 'question')}</span>
                  </label>
                )
              })}
            </div>
          </fieldset>
        </div>
      </Panel>
      <Panel>
        <div className="space-y-6">
          <div>
            <Segmented legend="Experience level" options={catalog.experience_levels} value={form.experience_level} onChange={(v) => set({ experience_level: v, difficulty: SUGGESTED[v] })} />
            <p className="mt-1.5 text-[13px] text-ink-3">This sets a suggested difficulty, which you can change.</p>
          </div>
          <Segmented legend="Difficulty" options={catalog.difficulties} value={form.difficulty} onChange={(v) => set({ difficulty: v })} />
          {usesStack && (
            <fieldset>
              <legend className="font-medium">Technology stack <span className="font-normal text-ink-3">(optional)</span></legend>
              <p className="mb-2.5 mt-0.5 text-[13px] text-ink-3">{isAi ? 'Questions will focus on these.' : 'Questions on these come first.'}</p>
              <div className="flex flex-wrap gap-2">
                {role.tech_stack.map((tech) => (
                  <label key={tech} className="cursor-pointer">
                    <input type="checkbox" className="peer sr-only" checked={form.tech_stack.includes(tech)}
                      onChange={(e) => set({ tech_stack: e.target.checked ? [...form.tech_stack, tech] : form.tech_stack.filter((t) => t !== tech) })} />
                    <span className="block rounded-md border border-line-strong/60 px-3 py-1.5 text-ink-2 transition-colors hover:bg-sunken peer-checked:border-accent peer-checked:bg-accent-soft peer-checked:font-medium peer-checked:text-accent peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-accent">{tech}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <Segmented legend="Number of questions" options={COUNTS} value={form.question_count} onChange={(v) => set({ question_count: v })} />
        </div>
      </Panel>
      <div className="flex flex-wrap items-center gap-4">
        <Button type="submit" size="lg" loading={busy}>Start interview</Button>
        <p className="text-[13px] text-ink-3">{plural(total, 'question')}, about {total * 3} minutes. {isAi ? (busy ? `${provider} is writing your first question…` : 'Difficulty adapts to your answers.') : 'Close matches fill in when a difficulty runs short.'}</p>
      </div>
    </form>
  )
}

export default function InterviewSetupPage() {
  const { data, error, loading, reload } = useAsync(getCatalog)
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />
  return <><PageHeader title="New interview" description="Choose what you want to practise." /><SetupForm catalog={data} /></>
}
