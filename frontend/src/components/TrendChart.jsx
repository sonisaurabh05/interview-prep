import { useEffect, useRef, useState } from 'react'
import { CATEGORY_LABELS, formatDate } from '../lib/format'

const H = 220
const PAD = { top: 16, right: 16, bottom: 28, left: 36 }

/** Interview scores over time: one line, so no legend. Hover, touch or arrow keys show the values. */
export default function TrendChart({ points }) {
  const box = useRef(null)
  const [width, setWidth] = useState(600)
  const [active, setActive] = useState(null)

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [])

  const inner = width - PAD.left - PAD.right
  const x = (i) => PAD.left + (points.length === 1 ? inner / 2 : (i / (points.length - 1)) * inner)
  const y = (score) => PAD.top + (1 - score / 100) * (H - PAD.top - PAD.bottom)
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p.score)}`).join('')
  const last = points.length - 1
  const shown = active != null && active <= last ? active : null

  const pick = (event) => {
    const px = event.clientX - box.current.getBoundingClientRect().left
    setActive(Math.max(0, Math.min(last, Math.round(((px - PAD.left) / Math.max(1, inner)) * last))))
  }
  const onKeyDown = (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!step) return
    event.preventDefault()
    setActive((i) => Math.max(0, Math.min(last, (i ?? (step > 0 ? -1 : last + 1)) + step)))
  }

  return (
    <div>
      <div ref={box} style={{ height: H }} className="relative touch-pan-y rounded" tabIndex={0} role="img" onPointerMove={pick} onPointerDown={pick}
        onPointerLeave={() => setActive(null)} onBlur={() => setActive(null)} onKeyDown={onKeyDown}
        aria-label={`Line chart of ${points.length} interview scores. First ${points[0].score}%, latest ${points[last].score}%.`}>
        <svg width={width} height={H} className="absolute left-0 top-0" aria-hidden>
          {[0, 50, 100].map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} className="stroke-line" />
              <text x={PAD.left - 8} y={y(tick) + 4} textAnchor="end" className="fill-ink-3 text-[11px] tabular-nums">{tick}</text>
            </g>
          ))}
          <text x={points.length === 1 ? x(0) : PAD.left} y={H - 6} textAnchor={points.length === 1 ? 'middle' : 'start'} className="fill-ink-3 text-[11px]">{formatDate(points[0].date)}</text>
          {points.length > 1 && <text x={width - PAD.right} y={H - 6} textAnchor="end" className="fill-ink-3 text-[11px]">{formatDate(points[last].date)}</text>}
          {shown != null && <line x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={H - PAD.bottom} className="stroke-line-strong" />}
          <path d={line} fill="none" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" className="stroke-accent" />
          {points.map((p, i) => (points.length <= 20 || i === shown || i === last) && (
            <circle key={p.id} cx={x(i)} cy={y(p.score)} r={i === shown ? 5 : 4} strokeWidth="2" className="fill-accent stroke-surface" />
          ))}
        </svg>
        {shown != null && (
          <div className="pointer-events-none absolute top-0 z-10 w-44 rounded-md border border-line bg-surface px-3 py-2 shadow-pop"
            style={{ left: Math.max(0, Math.min(width - 176, x(shown) > width / 2 ? x(shown) - 188 : x(shown) + 12)) }}>
            <p className="font-semibold">{points[shown].score}%</p>
            <p className="text-xs text-ink-2">{CATEGORY_LABELS[points[shown].category]}, {points[shown].role}</p>
            <p className="text-xs text-ink-3">{formatDate(points[shown].date)}</p>
          </div>
        )}
      </div>
      <details className="mt-3 text-[13px]">
        <summary className="w-fit cursor-pointer rounded text-ink-3 hover:text-ink">View as table</summary>
        <div className="mt-2 max-h-56 overflow-auto">
          <table className="w-full text-left">
            <thead className="text-ink-3"><tr><th className="py-1 font-medium">Date</th><th className="font-medium">Interview</th><th className="text-right font-medium">Score</th></tr></thead>
            <tbody>{points.map((p) => (
              <tr key={p.id} className="border-t border-line"><td className="py-1.5">{formatDate(p.date)}</td><td>{CATEGORY_LABELS[p.category]}, {p.role}</td><td className="text-right tabular-nums">{p.score}%</td></tr>
            ))}</tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
