import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return <div className="grid min-h-[65vh] place-items-center text-center"><div><p className="text-sm font-bold uppercase tracking-[0.25em] text-blue-600">404</p><h1 className="mt-3 text-4xl font-bold tracking-tight text-slate-950">This view slipped off the canvas.</h1><p className="mx-auto mt-3 max-w-md text-slate-600">The requested page does not exist in VizMind Studio.</p><Link to="/" className="mt-6 inline-flex items-center gap-2 rounded-lg bg-slate-950 px-4 py-2.5 text-sm font-semibold text-white"><ArrowLeft className="h-4 w-4" />Back to dashboard</Link></div></div>
}
