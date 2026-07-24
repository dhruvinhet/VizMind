import type { ReactNode } from 'react'

export function PageHeader({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description: string; action?: ReactNode }) {
  return <div className="mb-7 sm:flex sm:items-end sm:justify-between sm:gap-4"><div className="min-w-0 flex-1">{eyebrow && <p className="mb-2 text-xs font-bold uppercase tracking-[0.2em] text-violet-600">{eyebrow}</p>}<h1 className="break-words text-3xl font-bold tracking-tight text-slate-950 dark:text-white sm:text-4xl">{title}</h1><p className="mt-2 max-w-2xl text-slate-600 dark:text-slate-300">{description}</p></div>{action && <div className="mt-4 shrink-0 sm:mt-0">{action}</div>}</div>
}
