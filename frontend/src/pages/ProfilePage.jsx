import { useState } from 'react'
import PasswordInput from '../components/PasswordInput'
import { Button, ErrorState, Field, Input, Notice, PageHeader, PageSkeleton, Panel, Select } from '../components/ui'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { formatDate } from '../lib/format'
import { getCatalog, userAPI } from '../services/api'

export default function ProfilePage() {
  const { user, setUser } = useSession()
  const { data, error, loading, reload } = useAsync(getCatalog)
  const [form, setForm] = useState({ full_name: user.full_name, email: user.email, target_role: user.target_role || '' })
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const bind = (name) => ({ value: form[name], onChange: (e) => { setForm((f) => ({ ...f, [name]: e.target.value })); setErrors({}); setResult(null) } })
  // Send only what changed, so an older email that newer rules reject cannot block other edits.
  const current = { full_name: user.full_name, email: user.email, target_role: user.target_role || '' }
  const changes = Object.fromEntries(Object.entries(form).filter(([k, v]) => v.trim() !== current[k]).map(([k, v]) => [k, v.trim() || null]))
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setResult(null)
    try {
      const { user: saved } = await userAPI.update('email' in changes ? { ...changes, current_password: password } : changes)
      setUser(saved)
      setForm({ full_name: saved.full_name, email: saved.email, target_role: saved.target_role || '' })
      setPassword('')
      setResult(['good', 'Profile saved.'])
    } catch (err) {
      if (Object.keys(err.fields || {}).length) setErrors(err.fields)
      else setResult(['bad', err.message])
    } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Profile" description={user.created_at ? `Member since ${formatDate(user.created_at)}` : undefined} />
      <form onSubmit={submit} noValidate className="max-w-xl"><Panel><div className="space-y-5">
        {result && <Notice tone={result[0]}>{result[1]}</Notice>}
        <Field label="Full name" error={errors.full_name}>{(a) => <Input autoComplete="name" {...a} {...bind('full_name')} />}</Field>
        <Field label="Email" error={errors.email}>{(a) => <Input type="email" autoComplete="email" {...a} {...bind('email')} />}</Field>
        {'email' in changes && (
          <Field label="Current password" error={errors.current_password} hint="Needed to change your email, because you sign in with it.">
            {(a) => <PasswordInput autoComplete="current-password" {...a} value={password} onChange={(e) => { setPassword(e.target.value); setErrors({}) }} />}
          </Field>
        )}
        <Field label="Target role" error={errors.target_role} hint="Preselected when you set up an interview or check a resume.">
          {(a) => <Select {...a} {...bind('target_role')}><option value="">Not set</option>{data.roles.map((r) => <option key={r.name}>{r.name}</option>)}</Select>}
        </Field>
        <Button type="submit" loading={busy} disabled={!Object.keys(changes).length}>Save changes</Button>
      </div></Panel></form>
    </>
  )
}
