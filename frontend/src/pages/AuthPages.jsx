import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import Logo from '../components/Logo'
import PasswordInput from '../components/PasswordInput'
import { Button, Field, Input, Notice } from '../components/ui'
import { useSession } from '../context/session'

function validate(values, isSignup) {
  const errors = {}
  if (isSignup && !values.full_name.trim()) errors.full_name = 'Enter your name'
  if (!/^\S+@\S+\.\S+$/.test(values.email.trim())) errors.email = 'Enter a valid email address'
  if (!values.password) errors.password = 'Enter your password'
  else if (isSignup && values.password.length < 8) errors.password = 'Use at least 8 characters'
  return errors
}

function AuthForm({ mode }) {
  const isSignup = mode === 'signup'
  const session = useSession()
  const { state } = useLocation()
  const [values, setValues] = useState({ full_name: '', email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)

  const bind = (name) => ({
    name, value: values[name],
    onChange: (event) => {
      setValues((v) => ({ ...v, [name]: event.target.value }))
      setErrors((e) => ({ ...e, [name]: undefined }))
    },
  })

  const submit = async (event) => {
    event.preventDefault()
    const found = validate(values, isSignup)
    setErrors(found)
    setFailure('')
    if (Object.keys(found).length) {
      event.currentTarget.elements[Object.keys(found)[0]]?.focus()
      return
    }
    setBusy(true)
    try {
      if (isSignup) await session.signup(values)
      else await session.login({ email: values.email, password: values.password })
    } catch (error) {
      if (Object.keys(error.fields || {}).length) setErrors(error.fields)
      else setFailure(error.message)
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center px-4 py-10 sm:justify-center">
      <Link to="/" className="mb-8 rounded"><Logo /></Link>
      <main className="w-full max-w-[400px] rounded-xl border border-line bg-surface p-6 shadow-panel sm:p-8">
        <h1 className="text-xl font-semibold tracking-tight">{isSignup ? 'Create your account' : 'Sign in'}</h1>
        <p className="mt-1 text-ink-2">{isSignup ? 'Start practising in under a minute.' : 'Pick up where you left off.'}</p>
        {!isSignup && session.expired && !failure && <Notice className="mt-5">Your session has expired. Please sign in again.</Notice>}
        {failure && <Notice tone="bad" className="mt-5">{failure}</Notice>}
        <form onSubmit={submit} noValidate className="mt-6 space-y-4">
          {isSignup && <Field label="Full name" error={errors.full_name}>{(a) => <Input autoComplete="name" autoFocus {...bind('full_name')} {...a} />}</Field>}
          <Field label="Email" error={errors.email}>{(a) => <Input type="email" autoComplete="email" autoFocus={!isSignup} {...bind('email')} {...a} />}</Field>
          <Field label="Password" error={errors.password} hint={isSignup ? 'At least 8 characters' : undefined}>
            {(a) => <PasswordInput autoComplete={isSignup ? 'new-password' : 'current-password'} {...bind('password')} {...a} />}
          </Field>
          <Button type="submit" size="lg" loading={busy} className="w-full">{isSignup ? 'Create account' : 'Sign in'}</Button>
        </form>
      </main>
      <p className="mt-6 text-ink-2">
        {isSignup ? 'Already have an account? ' : 'New here? '}
        <Link to={isSignup ? '/login' : '/signup'} state={state} className="link">{isSignup ? 'Sign in' : 'Create an account'}</Link>
      </p>
    </div>
  )
}

export const LoginPage = () => <AuthForm key="login" mode="login" />
export const SignupPage = () => <AuthForm key="signup" mode="signup" />
