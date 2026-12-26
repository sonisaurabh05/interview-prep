import { useEffect } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import ServerWaking from './components/ServerWaking'
import { Button, ErrorState, PageSkeleton } from './components/ui'
import { useSession } from './context/session'
import AppLayout from './layouts/AppLayout'
import AnalyticsPage from './pages/AnalyticsPage'
import { LoginPage, SignupPage } from './pages/AuthPages'
import DashboardPage from './pages/DashboardPage'
import HistoryPage from './pages/HistoryPage'
import InterviewResultPage from './pages/InterviewResultPage'
import InterviewSessionPage from './pages/InterviewSessionPage'
import InterviewSetupPage from './pages/InterviewSetupPage'
import LandingPage from './pages/LandingPage'
import ProfilePage from './pages/ProfilePage'
import ResumePage from './pages/ResumePage'
import ResumeResultPage from './pages/ResumeResultPage'
import SettingsPage from './pages/SettingsPage'

function RequireAuth() {
  const { status, retry, leftOnPurpose } = useSession()
  const location = useLocation()
  // After signing out on purpose, the next person to sign in should start at the dashboard.
  const from = leftOnPurpose ? undefined : location.pathname + location.search
  if (status === 'signed-out') return <Navigate to="/login" replace state={{ from }} />
  if (status === 'signed-in') return <Outlet />
  return (
    <main className="mx-auto max-w-5xl p-8">
      {status === 'error'
        ? <ErrorState error={{ message: "We can't load your account. Check that the server is running." }} onRetry={retry} />
        : <PageSkeleton />}
    </main>
  )
}

function GuestOnly() {
  const { status } = useSession()
  const from = useLocation().state?.from
  return status === 'signed-in' ? <Navigate to={from || '/dashboard'} replace /> : <Outlet />
}

function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-ink-2">The address may be wrong, or the page may have moved.</p>
      <Button to="/">Go home</Button>
    </main>
  )
}

const TITLES = [
  ['/dashboard', 'Dashboard'], ['/interviews/new', 'New interview'], ['/interviews', 'Interview'], ['/history', 'History'],
  ['/analytics', 'Analytics'], ['/resume', 'Resume'], ['/profile', 'Profile'], ['/settings', 'Settings'],
  ['/login', 'Sign in'], ['/signup', 'Create account'],
]

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => {
    const title = TITLES.find(([path]) => pathname.startsWith(path))?.[1]
    document.title = title ? `${title} · Interview Prep` : 'Interview Prep'
    window.scrollTo(0, 0)
  }, [pathname])

  return (<>
    <ServerWaking />
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
      </Route>
      <Route element={<RequireAuth />}>
        <Route path="/interviews/:id/session" element={<InterviewSessionPage />} />
        <Route element={<AppLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/interviews/new" element={<InterviewSetupPage />} />
          <Route path="/interviews/:id" element={<InterviewResultPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/resume" element={<ResumePage />} />
          <Route path="/resume/:id" element={<ResumeResultPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  </>)
}
