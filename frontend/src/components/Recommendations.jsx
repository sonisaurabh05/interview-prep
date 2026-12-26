import { Link } from 'react-router-dom'

export default function Recommendations({ items }) {
  if (!items.length) return <p className="text-ink-2">Finish an interview to get suggestions based on your answers.</p>
  return (
    <ol className="space-y-4">
      {items.map((item) => (
        <li key={item.title}>
          <p className="font-medium">{item.title}</p>
          <p className="mt-0.5 text-[13px] text-ink-2">{item.detail}</p>
          {item.category && <Link className="link mt-1 inline-block text-[13px]" to={`/interviews/new?category=${item.category}`}>Start practising</Link>}
        </li>
      ))}
    </ol>
  )
}
