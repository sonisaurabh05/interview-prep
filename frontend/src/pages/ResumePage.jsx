import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FileText, X } from 'lucide-react'
import { AssessmentPrivacy, JobDescription } from '../components/AiAssessment'
import { Button, ErrorState, Field, IconButton, Notice, PageHeader, PageSkeleton, Panel, Select } from '../components/ui'
import { useSession } from '../context/session'
import { useAsync } from '../hooks/useAsync'
import { formatSize } from '../lib/format'
import { analysisAPI, getCatalog } from '../services/api'

export default function ResumePage() {
  const { user } = useSession()
  const navigate = useNavigate()
  const input = useRef(null)
  const { data, error: loadError, loading, reload } = useAsync(getCatalog)
  const [file, setFile] = useState(null)
  const [role, setRole] = useState(user.target_role || '')
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [useAi, setUseAi] = useState(false)
  const [job, setJob] = useState('')
  const [stage, setStage] = useState('')
  if (loading) return <PageSkeleton />
  if (loadError) return <ErrorState error={loadError} onRetry={reload} />

  const choose = (next) => {
    if (!next) return
    if (!/\.(pdf|docx)$/i.test(next.name)) return setError('Choose a PDF or DOCX file.')
    if (next.size > 5 * 1024 * 1024) return setError('Choose a file under 5 MB.')
    setError('')
    return setFile(next)
  }
  const submit = async (event) => {
    event.preventDefault()
    if (!file || !role) return setError(file ? 'Choose a target role.' : 'Choose a resume file.')
    setBusy(true)
    setError('')
    setStage('Checking your resume…')
    try {
      const { analysis } = await analysisAPI.upload(file, role)
      if (useAi) {
        setStage(`${data.ai.label} is assessing your resume. This can take up to a minute…`)
        // The next page shows the result, or why there is none, with a way to try again.
        await analysisAPI.assess(analysis.id, job).catch(() => {})
      }
      return navigate(`/resume/${analysis.id}`)
    } catch (err) {
      setBusy(false)
      setStage('')
      return setError(err.message)
    }
  }

  return (
    <>
      <PageHeader title="Resume check" description="See which skills your resume shows for a role, and what to fix."><Link className="link" to="/history?tab=resumes">Past checks</Link></PageHeader>
      <form onSubmit={submit} className="max-w-2xl space-y-6">
        {error && <Notice tone="bad">{error}</Notice>}
        <Panel>
          <div className="space-y-6">
            <div>
              <p className="mb-1.5 font-medium" id="resume-label">Resume</p>
              <input ref={input} type="file" accept=".pdf,.docx" className="sr-only" tabIndex={-1} aria-labelledby="resume-label" onChange={(e) => { choose(e.target.files[0]); e.target.value = '' }} />
              <div onDragOver={(e) => { e.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(e) => { e.preventDefault(); setDragging(false); choose(e.dataTransfer.files[0]) }}
                className={`rounded-md border border-dashed px-5 py-8 transition-colors ${dragging ? 'border-accent bg-accent-soft' : 'border-line-strong'}`}>
                {file ? (
                  <div className="flex items-center gap-3"><FileText size={20} className="shrink-0 text-ink-3" aria-hidden /><div className="min-w-0 flex-1"><p className="truncate font-medium">{file.name}</p><p className="text-[13px] text-ink-3">{formatSize(file.size)}</p></div><IconButton label="Remove file" icon={X} onClick={() => setFile(null)} /></div>
                ) : (
                  <div className="text-center"><Button variant="secondary" onClick={() => input.current.click()}>Choose file</Button><p className="mt-3 text-[13px] text-ink-3">Or drop it here. PDF or DOCX, up to 5 MB.</p></div>
                )}
              </div>
            </div>
            <Field label="Target role">{(a) => <Select {...a} value={role} onChange={(e) => setRole(e.target.value)}><option value="" disabled>Choose a role</option>{data.roles.map((r) => <option key={r.name}>{r.name}</option>)}</Select>}</Field>
          </div>
        </Panel>
        <Panel>
          {data.ai.enabled ? (
            <div className="space-y-5">
              <label className="flex cursor-pointer items-start gap-3">
                <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 accent-accent" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />
                <span><span className="block font-medium">Also get an AI assessment</span><AssessmentPrivacy ai={data.ai} /></span>
              </label>
              {useAi && <JobDescription value={job} onChange={setJob} />}
            </div>
          ) : <p className="text-ink-2">AI assessment is not set up on this server. You will get the keyword and format checks.</p>}
        </Panel>
        <div className="flex flex-wrap items-center gap-4"><Button type="submit" size="lg" loading={busy}>Check resume</Button><p role="status" className="text-[13px] text-ink-3">{stage || (useAi ? 'Your file stays on this server. Only its text is sent.' : 'Your file stays on this server. No AI service sees it.')}</p></div>
      </form>
    </>
  )
}
