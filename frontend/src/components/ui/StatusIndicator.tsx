export function StatusIndicator({ status }: { status: string }) {
  const okay = ['healthy', 'completed', 'valid'].includes(status.toLowerCase())
  const failed = ['failed', 'unhealthy', 'invalid'].includes(status.toLowerCase())
  return <span className="inline-flex items-center gap-2 text-sm font-medium text-slate-700"><span className={`h-2.5 w-2.5 rounded-full ${okay ? 'bg-emerald-500' : failed ? 'bg-rose-500' : 'bg-amber-500'}`} />{status}</span>
}
