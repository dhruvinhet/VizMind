import { CheckCircle2, Copy, Info, TriangleAlert, X, XCircle } from 'lucide-react'
import { useUiStore } from '../../stores/uiStore'

const icons = { success: CheckCircle2, info: Info, warning: TriangleAlert, error: XCircle }

export function NotificationCenter() {
  const notifications = useUiStore((state) => state.notifications)
  const dismiss = useUiStore((state) => state.dismissNotification)
  return <div aria-live="polite" aria-relevant="additions" className="pointer-events-none fixed right-4 top-20 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-3">{notifications.map((item) => { const Icon = icons[item.tone]; return <div className="pointer-events-auto flex gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xl dark:border-slate-700 dark:bg-slate-900" key={item.id}><Icon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-violet-600" /><div className="min-w-0 flex-1"><p className="font-semibold text-slate-950 dark:text-white">{item.title}</p>{item.message && <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{item.message}</p>}{item.diagnostics && <button className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-violet-700" onClick={() => void navigator.clipboard?.writeText(item.diagnostics ?? '')}><Copy className="h-3 w-3" />Copy diagnostics</button>}</div><button aria-label="Dismiss notification" className="h-fit rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700" onClick={() => dismiss(item.id)}><X className="h-4 w-4" /></button></div> })}</div>
}
