import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import InterviewRow from '../components/InterviewRow'
import { Badge, Button, ConfirmDialog, EmptyState, ErrorState, IconButton, Notice, PageHeader, PageSkeleton, Panel, ScoreBadge, Select, Tabs } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { CATEGORY_LABELS, formatDate } from '../lib/format'
import { analysisAPI, interviewAPI } from '../services/api'

const PAGE = 20

function DeleteDialog({ what, note, onDelete, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const confirm = async () => {
    setBusy(true)
    try { await onDelete() } catch (err) { setError(err.message); setBusy(false) }
  }
  return (
    <ConfirmDialog title={`Delete this ${what}?`} confirmLabel="Delete" danger busy={busy} onConfirm={confirm} onCancel={onClose}>
      {note} This cannot be undone.{error && <Notice tone="bad" className="mt-3">{error}</Notice>}
    </ConfirmDialog>
  )
}

function Interviews() {
  const [category, setCategory] = useState('')
  const [deleting, setDeleting] = useState(null)
  const [more, setMore] = useState({ busy: false, error: '' })
  const query = (offset) => interviewAPI.list({ limit: PAGE, offset, ...(category && { category }) })
  const { data, error, loading, reload, setData } = useAsync(() => query(0), category)

  const loadMore = async () => {
    setMore({ busy: true, error: '' })
    try {
      const next = await query(data.interviews.length)
      setData((d) => ({ ...next, interviews: [...d.interviews, ...next.interviews] }))
      setMore({ busy: false, error: '' })
    } catch (err) { setMore({ busy: false, error: err.message }) }
  }

  return (
    <div className="space-y-4">
      <Select aria-label="Filter by interview type" className="!w-52" disabled={more.busy} value={category} onChange={(e) => setCategory(e.target.value)}>
        <option value="">All interview types</option>
        {Object.entries(CATEGORY_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </Select>
      {loading ? <PageSkeleton /> : error ? <ErrorState error={error} onRetry={reload} /> : data.interviews.length === 0 ? (
        <Panel><EmptyState title={category ? `No ${CATEGORY_LABELS[category]} interviews` : 'No interviews yet'} action={<Button to={`/interviews/new${category ? `?category=${category}` : ''}`}>Start interview</Button>}>Your interviews and their feedback will be listed here.</EmptyState></Panel>
      ) : (
        <>
          <Panel flush><ul>{data.interviews.map((i) => <InterviewRow key={i.id} interview={i} action={<IconButton label="Delete interview" icon={Trash2} onClick={() => setDeleting(i.id)} />} />)}</ul></Panel>
          {more.error && <Notice tone="bad">{more.error}</Notice>}
          {data.interviews.length < data.total && <Button variant="secondary" loading={more.busy} onClick={loadMore}>Show more</Button>}
        </>
      )}
      {deleting && <DeleteDialog what="interview" note="Its answers, recordings and scores will be removed." onClose={() => setDeleting(null)}
        onDelete={async () => { await interviewAPI.remove(deleting); setDeleting(null); reload() }} />}
    </div>
  )
}

function Resumes() {
  const [deleting, setDeleting] = useState(null)
  const { data, error, loading, reload } = useAsync(analysisAPI.list)
  if (loading) return <PageSkeleton />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.analyses.length) return <Panel><EmptyState title="No resumes checked yet" action={<Button to="/resume">Upload resume</Button>}>Upload a resume to see how well it fits your role.</EmptyState></Panel>
  return (
    <>
      <Panel flush><ul>
        {data.analyses.map((a) => (
          <li key={a.id} className="flex items-center gap-2 border-t border-line pr-3 first:border-t-0 hover:bg-sunken/60">
            <Link to={`/resume/${a.id}`} className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-3.5 focus-visible:-outline-offset-2">
              <span className="min-w-0"><span className="block font-medium">{a.role}</span><span className="block truncate text-[13px] text-ink-3">{a.filename} · {formatDate(a.created_at)}</span></span>
              {a.method === 'simulated' ? <Badge>Placeholder scores</Badge> : <ScoreBadge score={a.overall_score} />}
            </Link>
            <IconButton label="Delete resume check" icon={Trash2} onClick={() => setDeleting(a.id)} />
          </li>
        ))}
      </ul></Panel>
      {deleting && <DeleteDialog what="resume check" note="Its results and the uploaded file will be removed." onClose={() => setDeleting(null)}
        onDelete={async () => { await analysisAPI.remove(deleting); setDeleting(null); reload() }} />}
    </>
  )
}

export default function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'resumes' ? 'resumes' : 'interviews'
  return (
    <>
      <PageHeader title="History" description="Everything you have practised and checked." />
      <Tabs value={tab} onChange={(value) => setParams(value === 'resumes' ? { tab: value } : {}, { replace: true })} tabs={[{ value: 'interviews', label: 'Interviews' }, { value: 'resumes', label: 'Resume checks' }]} />
      {tab === 'interviews' ? <Interviews /> : <Resumes />}
    </>
  )
}
