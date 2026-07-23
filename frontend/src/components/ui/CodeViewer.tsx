import type { ReactNode } from 'react'

export function CodeViewer({ children }: { children: ReactNode }) {
  return <code className="rounded-md bg-slate-100 px-1.5 py-1 font-mono text-xs text-slate-800">{children}</code>
}
