import { useEffect, useId, useRef } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, AlertTriangle, CheckCircle2, Info, Loader2 } from 'lucide-react'
import { scoreLabel, scoreTone } from '../lib/format'

const cx = (...parts) => parts.filter(Boolean).join(' ')

const BUTTON = {
  primary: 'bg-accent text-white hover:bg-accent-hover dark:text-page',
  secondary: 'border border-line-strong/60 bg-surface text-ink hover:bg-sunken',
  ghost: 'text-ink-2 hover:bg-sunken hover:text-ink',
  danger: 'bg-bad text-white hover:opacity-90 dark:text-page',
}

export function Button({ variant = 'primary', size = 'md', to, loading, icon: Icon, className, children, disabled, ...props }) {
  const classes = cx(
    'inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-md font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50',
    size === 'lg' ? 'h-11 px-5' : size === 'sm' ? 'h-8 px-3 text-[13px]' : 'h-9 px-4', BUTTON[variant], className)
  if (to) return <Link to={to} className={classes} {...props}>{Icon && <Icon size={16} aria-hidden />}{children}</Link>
  return (
    <button type="button" className={classes} disabled={disabled || loading} {...props}>
      {loading ? <Loader2 size={16} className="animate-spin" aria-hidden /> : Icon && <Icon size={16} aria-hidden />}
      {children}
    </button>
  )
}

export function IconButton({ label, icon: Icon, className, ...props }) {
  return (
    <button type="button" aria-label={label} title={label}
      className={cx('inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-ink-2 transition-colors hover:bg-sunken hover:text-ink disabled:opacity-50', className)} {...props}>
      <Icon size={18} aria-hidden />
    </button>
  )
}

export function Panel({ title, action, children, className, flush }) {
  return (
    <section className={cx('rounded-lg border border-line bg-surface shadow-panel', className)}>
      {title && (
        <header className="flex min-h-[52px] items-center justify-between gap-4 border-b border-line px-5 py-2">
          <h2 className="font-semibold">{title}</h2>{action}
        </header>
      )}
      <div className={flush ? '' : 'p-5'}>{children}</div>
    </section>
  )
}

export function PageHeader({ title, description, children }) {
  return (
    <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-ink-2">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  )
}

export function Field({ label, hint, error, children }) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-medium">{label}</label>
      {children({ id, 'aria-invalid': Boolean(error), 'aria-describedby': error || hint ? `${id}-note` : undefined })}
      {(error || hint) && <p id={`${id}-note`} className={cx('mt-1.5 text-[13px]', error ? 'text-bad' : 'text-ink-3')}>{error || hint}</p>}
    </div>
  )
}

export function Input({ className, ...props }) {
  return <input className={cx('control h-10 aria-[invalid=true]:border-bad', className)} {...props} />
}

export function Select({ className, children, ...props }) {
  return <select className={cx('control h-10', className)} {...props}>{children}</select>
}

/** A radio group drawn as one row of options. */
export function Segmented({ legend, options, value, onChange }) {
  const name = useId()
  return (
    <fieldset>
      <legend className="mb-1.5 font-medium">{legend}</legend>
      <div className="flex rounded-md border border-line-strong/60 bg-surface p-0.5">
        {options.map((o) => (
          <label key={o.value} className="relative flex-1 cursor-pointer">
            <input type="radio" name={name} className="peer sr-only" checked={value === o.value} onChange={() => onChange(o.value)} />
            <span className="block whitespace-nowrap rounded px-2 py-2 text-center text-ink-2 transition-colors hover:text-ink peer-checked:bg-accent-soft peer-checked:font-medium peer-checked:text-accent peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-accent">{o.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function Switch({ label, description, checked, onChange, disabled }) {
  const id = useId()
  return (
    <div className="flex items-center justify-between gap-6">
      <div>
        <p id={id} className="font-medium">{label}</p>
        <p id={`${id}-d`} className="mt-0.5 text-[13px] text-ink-3">{description}</p>
      </div>
      <button type="button" role="switch" aria-checked={checked} aria-labelledby={id} aria-describedby={`${id}-d`}
        disabled={disabled} onClick={() => onChange(!checked)}
        className={cx('h-6 w-10 shrink-0 rounded-full p-0.5 transition-colors', checked ? 'bg-accent' : 'bg-line-strong')}>
        <span className={cx('block h-5 w-5 rounded-full bg-surface transition-transform', checked && 'translate-x-4')} />
      </button>
    </div>
  )
}

const NOTICE = {
  info: ['bg-sunken text-ink-2', Info],
  good: ['bg-good-soft text-good', CheckCircle2],
  warn: ['bg-warn-soft text-warn', AlertTriangle],
  bad: ['bg-bad-soft text-bad', AlertCircle],
}
export function Notice({ tone = 'info', children, action, className }) {
  const [style, Icon] = NOTICE[tone]
  return (
    <div role={tone === 'bad' ? 'alert' : 'status'} className={cx('flex flex-wrap items-center gap-x-4 gap-y-2 rounded-md px-4 py-3', style, className)}>
      <div className="flex min-w-0 flex-1 basis-64 items-start gap-2.5">
        <Icon size={16} className="mt-0.5 shrink-0" aria-hidden /><div className="min-w-0">{children}</div>
      </div>
      {action}
    </div>
  )
}

const BADGE = {
  neutral: 'bg-sunken text-ink-2', good: 'bg-good-soft text-good', warn: 'bg-warn-soft text-warn',
  bad: 'bg-bad-soft text-bad', accent: 'bg-accent-soft text-accent',
}
export function Badge({ tone = 'neutral', children }) {
  return <span className={cx('inline-flex items-center whitespace-nowrap rounded px-2 py-0.5 text-xs font-medium', BADGE[tone])}>{children}</span>
}

export function ScoreBadge({ score }) {
  return <Badge tone={scoreTone(score)}>{score == null ? 'Not scored' : `${Math.round(score)}% · ${scoreLabel(score)}`}</Badge>
}

/** A labelled score. A null score reads "Not assessed" and draws no bar. */
export function ScoreRow({ label, score, detail }) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-4">
        <span className="font-medium">{label}</span>
        <span className="tabular-nums text-ink-2">{score == null ? 'Not assessed' : `${Math.round(score)}%`}</span>
      </div>
      {score != null && (
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-sunken" aria-hidden>
          <div className="h-full rounded-full bg-accent" style={{ width: `${score}%` }} />
        </div>
      )}
      {detail && <p className="mt-1.5 text-[13px] text-ink-3">{detail}</p>}
    </div>
  )
}

export function Stats({ items }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line shadow-panel lg:grid-cols-4">
      {items.map(({ label, value, note }) => (
        <div key={label} className="bg-surface px-5 py-4">
          <dt className="text-[13px] text-ink-3">{label}</dt>
          <dd className="mt-1 text-2xl font-semibold tracking-tight">{value}</dd>
          {note && <dd className="mt-0.5 text-[13px] text-ink-3">{note}</dd>}
        </div>
      ))}
    </dl>
  )
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="mt-1.5 max-w-sm text-ink-2">{children}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return <Notice tone="bad" action={onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>Try again</Button>}>{error.message}</Notice>
}

export function PageSkeleton() {
  return (
    <div role="status" aria-label="Loading" className="animate-pulse space-y-6">
      <div className="h-8 w-56 rounded-md bg-sunken" />
      <div className="h-24 rounded-lg bg-sunken" />
      <div className="h-72 rounded-lg bg-sunken" />
    </div>
  )
}

export function ConfirmDialog({ title, children, confirmLabel, danger, busy, onConfirm, onCancel }) {
  const ref = useRef(null)
  const id = useId()
  useEffect(() => { if (!ref.current.open) ref.current.showModal() }, [])
  return (
    <dialog ref={ref} aria-labelledby={id} onCancel={(e) => { e.preventDefault(); onCancel() }}
      className="w-[calc(100%-2rem)] max-w-md rounded-xl border border-line bg-surface p-6 text-ink shadow-pop backdrop:bg-[rgb(0_0_0/0.4)]">
      <h2 id={id} className="text-base font-semibold">{title}</h2>
      <div className="mt-2 text-ink-2">{children}</div>
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
        <Button variant={danger ? 'danger' : 'primary'} onClick={onConfirm} loading={busy}>{confirmLabel}</Button>
      </div>
    </dialog>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="group" className="mb-5 flex gap-6 overflow-x-auto border-b border-line">
      {tabs.map((tab) => (
        <button key={tab.value} type="button" aria-pressed={value === tab.value} onClick={() => onChange(tab.value)}
          className={cx('-mb-px whitespace-nowrap border-b-2 px-0.5 pb-2.5 font-medium transition-colors focus-visible:-outline-offset-2',
            value === tab.value ? 'border-accent text-ink' : 'border-transparent text-ink-3 hover:text-ink')}>{tab.label}</button>
      ))}
    </div>
  )
}
