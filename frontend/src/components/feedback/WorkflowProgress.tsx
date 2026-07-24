import { Check, Circle, LoaderCircle, Square } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../ui/Button'

const stages = ['Dataset', 'Semantic', 'Planning', 'Validation', 'Explanation', 'Rendering']

export function WorkflowProgress({ startedAt, onCancel }: { startedAt: number; onCancel: () => void }) {
  const [elapsed, setElapsed] = useState(() => Math.max(0, Date.now() - startedAt))
  useEffect(() => {
    const timer = window.setInterval(() => setElapsed(Math.max(0, Date.now() - startedAt)), 250)
    return () => window.clearInterval(timer)
  }, [startedAt])
  const current = Math.min(stages.length - 1, Math.floor(elapsed / 1_600))
  const seconds = Math.floor(elapsed / 1000)
  return (
    <section aria-live="polite" aria-busy="true" className="rounded-2xl border border-violet-200 bg-violet-50/70 p-4 dark:border-violet-900 dark:bg-violet-950/30">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-slate-950 dark:text-white">Building your visualization</p>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{seconds}s elapsed · stage position is estimated while the synchronous API runs</p>
        </div>
        <Button variant="secondary" size="sm" onClick={onCancel}><Square className="h-3.5 w-3.5" />Cancel request</Button>
      </div>
      <ol className="mt-4 grid grid-cols-3 gap-2 sm:grid-cols-6" aria-label="Estimated workflow stages">
        {stages.map((stage, index) => {
          const complete = index < current
          const active = index === current
          const Icon = complete ? Check : active ? LoaderCircle : Circle
          return <li className={`rounded-xl border px-2 py-2 text-center text-[11px] font-semibold ${active ? 'border-violet-400 bg-white text-violet-700' : complete ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-slate-200 bg-white/60 text-slate-500'}`} key={stage}><Icon aria-hidden="true" className={`mx-auto mb-1 h-3.5 w-3.5 ${active ? 'animate-spin' : ''}`} />{stage}</li>
        })}
      </ol>
    </section>
  )
}
