import { Link } from 'react-router-dom'
import Logo from '../components/Logo'
import { Badge, Button, ScoreRow } from '../components/ui'
import { useSession } from '../context/session'

const STEPS = [
  ['Set up an interview', 'Choose your role, the interview type and how hard it should be. Questions come from a curated bank of over 100.'],
  ['Answer like it is real', 'Take one question at a time. Write your answer, and record yourself if you want to hear how you sound.'],
  ['See what to fix', 'Each answer is checked for key concepts, structure, clarity and wording. Your progress is tracked over time.'],
]

export default function LandingPage() {
  const { status } = useSession()
  const signedIn = status === 'signed-in'
  const cta = signedIn ? { to: '/dashboard', children: 'Open dashboard' } : { to: '/signup', children: 'Create free account' }
  return (
    <div className="min-h-screen bg-surface">
      <header className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
        <Link to="/" className="rounded"><Logo /></Link>
        <nav aria-label="Account" className="flex items-center gap-1">
          {!signedIn && <Button to="/login" variant="ghost">Sign in</Button>}
          <Button {...cta} className={signedIn ? '' : 'hidden sm:inline-flex'} />
        </nav>
      </header>
      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-12 lg:grid-cols-2 lg:pb-28 lg:pt-20">
          <div>
            <h1 className="text-4xl font-semibold leading-[1.1] tracking-tight sm:text-5xl">Practise the interview before it counts.</h1>
            <p className="mt-5 max-w-lg text-lg text-ink-2">Take mock interviews for your role, get specific feedback on every answer, and check whether your resume shows the skills employers look for.</p>
            <div className="mt-8 flex flex-wrap gap-3"><Button {...cta} size="lg" />{!signedIn && <Button to="/login" size="lg" variant="secondary">Sign in</Button>}</div>
          </div>
          <figure className="rounded-xl border border-line bg-page p-5 shadow-panel sm:p-7">
            <figcaption className="flex items-center justify-between text-[13px] text-ink-3"><span>Example feedback</span><Badge tone="good">82% · Strong</Badge></figcaption>
            <p className="mt-4 text-base font-medium">Describe how you would optimise a slow database query.</p>
            <p className="mt-3 border-l-2 border-line pl-4 text-ink-2">“First I would read the query plan to see where the time goes. In my last project, a missing index meant we scanned two million rows…”</p>
            <div className="mt-6 space-y-4">
              <ScoreRow label="Concept coverage" score={80} detail="Mentions index, query plan and measuring. Consider covering caching." />
              <ScoreRow label="Answer structure" score={88} />
              <ScoreRow label="Clarity" score={92} />
            </div>
          </figure>
        </section>
        <section className="border-y border-line bg-page">
          <div className="mx-auto max-w-6xl px-5 py-16 lg:py-20">
            <h2 className="text-2xl font-semibold tracking-tight">How it works</h2>
            <ol className="mt-8 grid gap-8 md:grid-cols-3">
              {STEPS.map(([title, text], i) => (
                <li key={title} className="border-t border-line-strong pt-4"><p className="text-ink-3">{i + 1}</p><h3 className="mt-2 text-base font-semibold">{title}</h3><p className="mt-1.5 text-ink-2">{text}</p></li>
              ))}
            </ol>
          </div>
        </section>
        <section className="mx-auto grid max-w-6xl gap-10 px-5 py-16 md:grid-cols-2 lg:py-20">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">A resume check you can verify</h2>
            <p className="mt-3 text-ink-2">Upload a PDF or Word file to see which skills for your role appear in it, which sections are missing, and a 7-day plan that starts with your biggest gaps.</p>
          </div>
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">Clear about its limits</h2>
            <p className="mt-3 text-ink-2">In an AI interview, a language model judges whether your answer is correct, clear and relevant, and shows you a stronger one. In a question bank interview, fixed rules check which ideas you covered. Every result says which one scored it, and AI can be wrong.</p>
          </div>
        </section>
      </main>
      <footer className="border-t border-line"><div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-6 text-ink-3"><Logo /><p>Your recordings and resumes are visible only in your account.</p></div></footer>
    </div>
  )
}
