import { LoaderCircle } from 'lucide-react'
import { useUiStore } from '../../stores/uiStore'

export function LoadingOverlay() {
  const operation = useUiStore((state) => state.loadingMessage)
  if (!operation) return null
  return <div className="fixed inset-0 z-[60] grid place-items-center bg-slate-950/35 backdrop-blur-sm"><div className="flex items-center gap-3 rounded-2xl bg-white px-6 py-5 shadow-2xl"><LoaderCircle className="h-6 w-6 animate-spin text-blue-600" /><div><p className="font-semibold text-slate-950">Working on it</p><p className="text-sm text-slate-500">{operation}</p></div></div></div>
}
