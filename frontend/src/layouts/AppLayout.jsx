import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { BarChart3, FileText, History, LayoutGrid, LogOut, Menu, MessageSquare, PanelLeft, Settings, X } from 'lucide-react'
import Logo from '../components/Logo'
import { IconButton } from '../components/ui'
import { useSession } from '../context/session'

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutGrid },
  { to: '/interviews/new', label: 'New interview', icon: MessageSquare },
  { to: '/history', label: 'History', icon: History },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/resume', label: 'Resume', icon: FileText },
]
const itemClass = 'flex h-9 w-full items-center gap-3 rounded-md px-2.5 font-medium transition-colors'

function Sidebar({ compact }) {
  const { user, logout } = useSession()
  const label = compact ? 'sr-only' : 'truncate'
  const link = ({ to, label: text, icon: Icon }) => (
    <li key={to}>
      <NavLink to={to} title={compact ? text : undefined}
        className={({ isActive }) => `${itemClass} ${isActive ? 'bg-accent-soft text-accent' : 'text-ink-2 hover:bg-sunken hover:text-ink'}`}>
        <Icon size={18} className="shrink-0" aria-hidden /><span className={label}>{text}</span>
      </NavLink>
    </li>
  )
  return (
    <div className="flex h-full flex-col p-3">
      <Link to="/dashboard" className="flex h-10 items-center rounded-md px-1.5"><Logo compact={compact} /></Link>
      <nav aria-label="Main" className="mt-5 flex-1"><ul className="space-y-1">{NAV.map(link)}</ul></nav>
      <ul className="space-y-1 border-t border-line pt-3">
        {link({ to: '/settings', label: 'Settings', icon: Settings })}
        <li>
          <button type="button" onClick={logout} title={compact ? 'Sign out' : undefined} className={`${itemClass} text-ink-2 hover:bg-sunken hover:text-ink`}>
            <LogOut size={18} className="shrink-0" aria-hidden /><span className={label}>Sign out</span>
          </button>
        </li>
        <li>
          <NavLink to="/profile" title={compact ? 'Profile' : undefined}
            className={({ isActive }) => `mt-2 flex items-center gap-3 rounded-md p-1.5 transition-colors ${isActive ? 'bg-accent-soft' : 'hover:bg-sunken'}`}>
            <span aria-hidden className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-ink text-[11px] font-semibold text-page">{user.avatar_initials || '?'}</span>
            <span className={compact ? 'sr-only' : 'min-w-0'}>
              <span className="block truncate font-medium">{user.full_name}</span>
              <span className="block truncate text-xs text-ink-3">{user.target_role || 'No target role set'}</span>
            </span>
          </NavLink>
        </li>
      </ul>
    </div>
  )
}

export default function AppLayout() {
  const { settings, updateSettings } = useSession()
  const { pathname } = useLocation()
  const [openAt, setOpenAt] = useState(null) // the path the menu was opened on, so navigating closes it
  const menuOpen = openAt === pathname
  const compact = settings.compact_sidebar

  useEffect(() => {
    if (!menuOpen) return undefined
    const onKey = (event) => event.key === 'Escape' && setOpenAt(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [menuOpen])

  return (
    <div className="min-h-screen lg:flex">
      <aside className={`sticky top-0 hidden h-screen shrink-0 border-r border-line bg-surface transition-[width] lg:block ${compact ? 'w-[60px]' : 'w-60'}`}>
        <Sidebar compact={compact} />
        <IconButton label={compact ? 'Expand sidebar' : 'Collapse sidebar'} icon={PanelLeft}
          onClick={() => updateSettings({ compact_sidebar: !compact }).catch(() => {})}
          className="absolute -right-10 top-3.5 !h-8 !w-8" />
      </aside>

      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-line bg-surface px-4 lg:hidden">
        <Link to="/dashboard" className="rounded"><Logo /></Link>
        <IconButton label="Open menu" icon={Menu} aria-expanded={menuOpen} onClick={() => setOpenAt(pathname)} />
      </header>
      {menuOpen && (
        <div className="fixed inset-0 z-30 lg:hidden">
          <button type="button" aria-label="Close menu" className="absolute inset-0 bg-[rgb(0_0_0/0.4)]" onClick={() => setOpenAt(null)} />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] bg-surface shadow-pop">
            <Sidebar />
            <IconButton label="Close menu" icon={X} autoFocus onClick={() => setOpenAt(null)} className="absolute right-2 top-3" />
          </div>
        </div>
      )}

      <main className="min-w-0 flex-1 px-4 py-6 sm:px-8 lg:px-12 lg:py-10"><div className="mx-auto max-w-5xl"><Outlet /></div></main>
    </div>
  )
}
