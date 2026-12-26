import { useState } from 'react'
import PasswordInput from '../components/PasswordInput'
import { Button, ErrorState, Field, Notice, PageHeader, Panel, Switch } from '../components/ui'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { formatCost, plural } from '../lib/format'
import { aiAPI, getCatalog, userAPI } from '../services/api'
import { tokens } from '../services/http'

const EMPTY = { current_password: '', new_password: '', confirm: '' }

function PasswordForm() {
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const bind = (name) => ({ value: form[name], onChange: (e) => { setForm((f) => ({ ...f, [name]: e.target.value })); setErrors((x) => ({ ...x, [name]: undefined })) } })
  const submit = async (event) => {
    event.preventDefault()
    setResult(null)
    const found = {}
    if (!form.current_password) found.current_password = 'Enter your current password'
    if (form.new_password.length < 8) found.new_password = 'Use at least 8 characters'
    else if (form.new_password === form.current_password) found.new_password = 'Choose a different password'
    if (form.confirm !== form.new_password) found.confirm = 'Passwords do not match'
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      tokens.save(await userAPI.changePassword({ current_password: form.current_password, new_password: form.new_password }))
      setForm(EMPTY)
      setResult(['good', 'Password updated. Your other devices have been signed out.'])
    } catch (err) {
      if (Object.keys(err.fields || {}).length) setErrors(err.fields)
      else setResult(['bad', err.message])
    } finally { setBusy(false) }
  }
  return (
    <Panel title="Password">
      <form onSubmit={submit} noValidate className="space-y-4">
        {result && <Notice tone={result[0]}>{result[1]}</Notice>}
        <Field label="Current password" error={errors.current_password}>{(a) => <PasswordInput autoComplete="current-password" {...a} {...bind('current_password')} />}</Field>
        <Field label="New password" error={errors.new_password} hint="At least 8 characters">{(a) => <PasswordInput autoComplete="new-password" {...a} {...bind('new_password')} />}</Field>
        <Field label="Confirm new password" error={errors.confirm}>{(a) => <PasswordInput autoComplete="new-password" {...a} {...bind('confirm')} />}</Field>
        <Button type="submit" loading={busy}>Update password</Button>
      </form>
    </Panel>
  )
}

const OPERATIONS = { first_question: 'Starting interviews', answer: 'Evaluating answers', next_question: 'Choosing questions', report: 'Writing reports', resume: 'Assessing resumes' }

function AiUsage() {
  const { data, error, loading, reload } = useAsync(() => Promise.all([aiAPI.usage(), getCatalog()]))
  if (loading) return <Panel title="AI usage"><div className="h-16 animate-pulse rounded-md bg-sunken" /></Panel>
  if (error) return <Panel title="AI usage"><ErrorState error={error} onRetry={reload} /></Panel>
  const [usage, { ai }] = data
  return (
    <Panel title="AI usage">
      <p className="text-ink-2">{ai.enabled ? `AI features use ${ai.label}. You have made ${usage.calls_today} of ${usage.daily_limit} AI requests in the last 24 hours.` : 'AI features are not set up on this server.'}</p>
      {usage.calls > 0 && (
        <>
          <dl className="mt-4 space-y-2 border-t border-line pt-4">
            {usage.by_operation.map((o) => <div key={o.operation} className="flex justify-between gap-4"><dt>{OPERATIONS[o.operation] || o.operation}</dt><dd className="tabular-nums text-ink-2">{plural(o.calls, 'request')}, {o.tokens.toLocaleString('en')} tokens</dd></div>)}
          </dl>
          <p className="mt-4 text-[13px] text-ink-3">
            Last {usage.days} days. {usage.free_tier
              ? `This server only uses free models. The same use on a paid plan would cost about ${formatCost(usage.estimated_cost_usd)}.`
              : `Estimated cost at list prices: ${formatCost(usage.estimated_cost_usd)}.`}{usage.cost_incomplete && ' Some requests used a model whose price we do not know, so this is too low.'}
          </p>
        </>
      )}
    </Panel>
  )
}

function Devices() {
  const { logoutAll } = useSession()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async () => {
    setBusy(true)
    setError('')
    try { await logoutAll() } catch (err) { setError(err.message); setBusy(false) }
  }
  return (
    <Panel title="Devices">
      {error && <Notice tone="bad" className="mb-4">{error}</Notice>}
      <p className="mb-4 text-ink-2">Lost a device or used a shared computer? This signs you out everywhere, including here.</p>
      <Button variant="secondary" loading={busy} onClick={submit}>Sign out of all devices</Button>
    </Panel>
  )
}

export default function SettingsPage() {
  const { settings, updateSettings } = useSession()
  const [error, setError] = useState('')
  const toggle = (name) => ({
    checked: settings[name],
    onChange: (value) => { setError(''); updateSettings({ [name]: value }).catch((err) => setError(err.message)) },
  })
  return (
    <>
      <PageHeader title="Settings" />
      <div className="max-w-xl space-y-6">
        <Panel title="Preferences"><div className="space-y-6">
          {error && <Notice tone="bad">{error}</Notice>}
          <Switch label="Dark mode" description="Use a dark theme on every device you sign in to." {...toggle('dark_mode')} />
          <Switch label="Compact sidebar" description="Show icons only on large screens." {...toggle('compact_sidebar')} />
          <Switch label="Email notifications" description="We don't send email yet. Your choice will apply once we do." {...toggle('email_notifications')} />
        </div></Panel>
        <AiUsage />
        <PasswordForm />
        <Devices />
      </div>
    </>
  )
}
