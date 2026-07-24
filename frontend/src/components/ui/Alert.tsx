import { AlertCircle, CheckCircle2, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

type Tone = 'info' | 'success' | 'warning' | 'danger'
const config = {
  info: { Icon: Info, style: 'border-blue-200 bg-blue-50 text-blue-950' },
  success: { Icon: CheckCircle2, style: 'border-emerald-200 bg-emerald-50 text-emerald-950' },
  warning: { Icon: TriangleAlert, style: 'border-amber-200 bg-amber-50 text-amber-950' },
  danger: { Icon: AlertCircle, style: 'border-rose-200 bg-rose-50 text-rose-950' },
} satisfies Record<Tone, { Icon: typeof Info; style: string }>

export function Alert({ title, children, tone = 'info' }: { title: string; children?: ReactNode; tone?: Tone }) {
  const { Icon, style } = config[tone]
  return <div role="alert" className={`flex gap-3 rounded-xl border p-4 ${style}`}><Icon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" /><div className="min-w-0"><p className="font-semibold">{title}</p>{children && <div className="mt-1 text-sm opacity-80">{children}</div>}</div></div>
}
