import { Link } from 'react-router-dom'
import { CATEGORY_LABELS, DIFFICULTY_LABELS, formatDate } from '../lib/format'
import { Badge, ScoreBadge } from './ui'

export default function InterviewRow({ interview: i, action }) {
  const done = i.status === 'completed'
  return (
    <li className="flex items-center gap-2 border-t border-line pr-3 first:border-t-0 hover:bg-sunken/60">
      <Link to={done ? `/interviews/${i.id}` : `/interviews/${i.id}/session`}
        className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-3.5 focus-visible:-outline-offset-2">
        <span className="min-w-0">
          <span className="flex items-center gap-2 font-medium">{CATEGORY_LABELS[i.category]} interview{i.mode === 'ai' && <Badge>AI</Badge>}</span>
          <span className="block text-[13px] text-ink-3">{i.role} · {DIFFICULTY_LABELS[i.difficulty]} · {i.answered_count} of {i.question_count} answered · {formatDate(i.completed_at || i.created_at)}</span>
        </span>
        {done ? <ScoreBadge score={i.overall_score} /> : <Badge tone="accent">In progress</Badge>}
      </Link>
      {action}
    </li>
  )
}
