import { BarChart3, CircleHelp, DatabaseZap, House, Menu, PanelLeftClose, Settings, Sparkles, Upload, Workflow, X } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { LoadingOverlay } from '../components/feedback/LoadingOverlay'
import { NotificationCenter } from '../components/feedback/NotificationCenter'
import { useHealthQuery } from '../hooks/useWorkflowApi'
import { useUiStore } from '../stores/uiStore'
import { useWorkflowStore } from '../stores/workflowStore'
import { formatFileSize } from '../utils/format'

const navigation = [
  { to: '/', label: 'Dashboard', icon: House, end: true },
  { to: '/upload', label: 'Upload', icon: Upload },
  { to: '/workspace', label: 'Workspace', icon: Sparkles },
]
const secondary = [{ to: '/settings', label: 'Settings', icon: Settings }, { to: '/about', label: 'About', icon: CircleHelp }]

function NavItem({ to, label, icon: Icon, end = false }: (typeof navigation)[number]) {
  return <NavLink end={end} onClick={() => useUiStore.getState().closeSidebar()} to={to} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-300 hover:bg-white/10 hover:text-white'}`}><Icon className="h-4.5 w-4.5" />{label}</NavLink>
}

export function AppShell() {
  const sidebarOpen = useUiStore((state) => state.sidebarOpen)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const upload = useWorkflowStore((state) => state.upload)
  const { data: health } = useHealthQuery()
  const location = useLocation()
  return <div className="min-h-screen bg-slate-50 text-slate-900">
    {sidebarOpen && <button aria-label="Close navigation" className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden" onClick={toggleSidebar} />}
    <aside className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-slate-950 px-4 py-5 transition-transform lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}>
      <div className="mb-8 flex items-center justify-between px-2"><NavLink to="/" className="flex items-center gap-2.5 text-white"><span className="grid h-9 w-9 place-items-center rounded-xl bg-blue-600"><BarChart3 className="h-5 w-5" /></span><span><span className="block font-bold tracking-tight">VizMind</span><span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">Studio</span></span></NavLink><button className="rounded p-1 text-slate-400 hover:text-white lg:hidden" onClick={toggleSidebar}><X className="h-5 w-5" /></button></div>
      <nav className="space-y-1">{navigation.map((item) => <NavItem key={item.to} {...item} />)}</nav>
      {upload && <div className="mt-7 rounded-xl border border-white/10 bg-white/5 p-3"><div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400"><DatabaseZap className="h-4 w-4" />Active dataset</div><p className="truncate text-sm font-medium text-white">{upload.filename}</p><p className="mt-1 text-xs text-slate-400">{formatFileSize(upload.size_bytes)}</p></div>}
      <div className="mt-auto space-y-1 border-t border-white/10 pt-4">{secondary.map((item) => <NavItem key={item.to} {...item} />)}</div>
    </aside>
    <div className="lg:pl-64"><header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-7"><div className="flex items-center gap-3"><button aria-label="Open navigation" className="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden" onClick={toggleSidebar}><Menu className="h-5 w-5" /></button><div className="hidden items-center gap-2 text-sm text-slate-500 sm:flex"><Workflow className="h-4 w-4" /><span>{location.pathname === '/' ? 'Overview' : location.pathname.split('/').filter(Boolean).join(' / ')}</span></div></div><div className="flex items-center gap-2 text-xs font-semibold text-slate-500"><span className={`h-2 w-2 rounded-full ${health ? 'bg-emerald-500' : 'bg-slate-300'}`} />{health ? `API ${health.framework_version}` : 'API unavailable'}</div></header><main className="mx-auto max-w-[1500px] px-4 py-7 sm:px-7 sm:py-9"><Outlet /></main></div>
    <NotificationCenter /><LoadingOverlay />
  </div>
}
