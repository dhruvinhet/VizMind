import { BarChart3, CircleHelp, DatabaseZap, House, Menu, Settings, Sparkles, Upload, X } from 'lucide-react'
import { useEffect } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { ErrorBoundary } from '../components/feedback/ErrorBoundary'
import { NotificationCenter } from '../components/feedback/NotificationCenter'
import { useHealthQuery } from '../hooks/useWorkflowApi'
import { useSettingsStore } from '../stores/settingsStore'
import { useUiStore } from '../stores/uiStore'
import { useWorkflowStore } from '../stores/workflowStore'
import { formatFileSize } from '../utils/format'

const navigation = [
  { to: '/', label: 'Home', icon: House, end: true },
  { to: '/upload', label: 'Add data', icon: Upload },
  { to: '/workspace', label: 'AI workspace', icon: Sparkles },
]
const secondary = [{ to: '/settings', label: 'Settings', icon: Settings }, { to: '/about', label: 'About', icon: CircleHelp }]

function NavItem({ to, label, icon: Icon, end = false }: (typeof navigation)[number]) {
  return <NavLink end={end} onClick={() => useUiStore.getState().closeSidebar()} to={to} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold outline-none transition focus-visible:ring-2 focus-visible:ring-violet-400 ${isActive ? 'bg-violet-600 text-white shadow-lg shadow-violet-950/20' : 'text-slate-300 hover:bg-white/10 hover:text-white'}`}><Icon aria-hidden="true" className="h-[18px] w-[18px]" />{label}</NavLink>
}

function pageLabel(pathname: string): string {
  if (pathname === '/') return 'Home'
  if (pathname.startsWith('/workflows/')) return 'Workflow result'
  if (pathname === '/workspace') return 'AI workspace'
  if (pathname === '/upload') return 'Add data'
  if (pathname === '/settings') return 'Settings'
  if (pathname === '/about') return 'About'
  return 'Page not found'
}

export function AppShell() {
  const sidebarOpen = useUiStore((state) => state.sidebarOpen)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const closeSidebar = useUiStore((state) => state.closeSidebar)
  const upload = useWorkflowStore((state) => state.upload)
  const uploads = useWorkflowStore((state) => state.uploads)
  const density = useSettingsStore((state) => state.density)
  const theme = useSettingsStore((state) => state.theme)
  const health = useHealthQuery()
  const location = useLocation()
  useEffect(() => {
    const dark = theme === 'dark' || (theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
    document.documentElement.classList.toggle('dark', dark)
    document.documentElement.dataset.density = density
  }, [density, theme])
  useEffect(() => {
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') closeSidebar() }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [closeSidebar])
  const apiStatus = health.isError ? 'unavailable' : health.data?.status ?? 'checking'

  return <div className="min-h-screen overflow-x-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
    <a className="skip-link" href="#main-content">Skip to main content</a>
    {sidebarOpen && <button aria-label="Close navigation overlay" className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden" onClick={closeSidebar} />}
    <aside aria-label="Primary navigation" className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-[#11111a] px-4 py-5 transition-transform lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}>
      <div className="mb-7 flex items-center justify-between px-2"><NavLink to="/" className="flex items-center gap-2.5 text-white"><span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500"><BarChart3 className="h-5 w-5" /></span><span><span className="block font-bold tracking-tight">VizMind</span><span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-violet-300">Intelligence Studio</span></span></NavLink><button aria-label="Close navigation" className="rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden" onClick={closeSidebar}><X className="h-5 w-5" /></button></div>
      <nav aria-label="Main pages" className="space-y-1">{navigation.map((item) => <NavItem key={item.to} {...item} />)}</nav>
      {upload && <div className="mt-7 rounded-2xl border border-white/10 bg-white/5 p-3"><div className="mb-2 flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-slate-400"><span className="flex items-center gap-2"><DatabaseZap className="h-3.5 w-3.5" />Active data</span><span>{uploads.length}</span></div><p className="truncate text-sm font-semibold text-white">{upload.filename}</p><p className="mt-1 text-xs text-slate-400">{formatFileSize(upload.size_bytes)} · {upload.format.toUpperCase()}</p></div>}
      <div className="mt-auto space-y-1 border-t border-white/10 pt-4">{secondary.map((item) => <NavItem key={item.to} {...item} />)}</div>
    </aside>
    <div className="lg:pl-64"><header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur dark:border-slate-800 dark:bg-slate-950/90 sm:px-7"><div className="flex items-center gap-3"><button aria-label="Open navigation" aria-expanded={sidebarOpen} className="rounded-lg border border-slate-200 p-2 text-slate-600 outline-none focus-visible:ring-2 focus-visible:ring-violet-500 dark:border-slate-700 dark:text-slate-300 lg:hidden" onClick={toggleSidebar}><Menu className="h-5 w-5" /></button><p className="text-sm font-semibold text-slate-700 dark:text-slate-200">{pageLabel(location.pathname)}</p></div><div aria-live="polite" className="flex items-center gap-2 text-xs font-semibold text-slate-500"><span aria-hidden="true" className={`h-2 w-2 rounded-full ${apiStatus === 'healthy' ? 'bg-emerald-500' : apiStatus === 'degraded' ? 'bg-amber-500' : apiStatus === 'unavailable' ? 'bg-rose-500' : 'animate-pulse bg-slate-300'}`} />API {apiStatus}{health.isFetching && health.data ? ' · checking' : ''}</div></header><main className="mx-auto max-w-[1800px] px-4 py-6 sm:px-7 sm:py-8" id="main-content" tabIndex={-1}><ErrorBoundary resetKey={location.pathname} title="This page could not load"><Outlet /></ErrorBoundary></main></div>
    <NotificationCenter />
  </div>
}
