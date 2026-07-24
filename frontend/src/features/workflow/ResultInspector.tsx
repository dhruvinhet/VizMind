import { Braces, FileCheck2, Lightbulb, Route } from 'lucide-react'
import { useState } from 'react'
import type { WorkflowPayload } from '../../types/workflow'
import { ExplanationViewer } from '../explanation/ExplanationViewer'
import { ValidationViewer } from '../validation/ValidationViewer'
import { WorkflowMetadata } from './WorkflowMetadata'
import { JsonViewer } from '../../components/ui/JsonViewer'

type Tab = 'validation' | 'explanation' | 'trace' | 'metadata'
const tabs: Array<{ id: Tab; label: string; icon: typeof FileCheck2 }> = [
  { id: 'validation', label: 'Validation', icon: FileCheck2 },
  { id: 'explanation', label: 'Why', icon: Lightbulb },
  { id: 'trace', label: 'Plan', icon: Route },
  { id: 'metadata', label: 'Details', icon: Braces },
]

export function ResultInspector({ workflow }: { workflow: WorkflowPayload }) {
  const [tab, setTab] = useState<Tab>(workflow.validation_report?.is_valid === false ? 'validation' : 'explanation')
  return <aside aria-label="Result inspector" className="min-w-0 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="grid grid-cols-4 border-b border-slate-100 p-1 dark:border-slate-800" role="tablist" aria-label="Result evidence">{tabs.map(({ id, label, icon: Icon }) => <button aria-controls={`inspector-${id}`} aria-selected={tab === id} className={`rounded-lg px-1 py-2 text-[11px] font-semibold ${tab === id ? 'bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-200' : 'text-slate-500 hover:bg-slate-50 dark:hover:bg-slate-800'}`} id={`tab-${id}`} key={id} onClick={() => setTab(id)} role="tab"><Icon aria-hidden="true" className="mx-auto mb-1 h-3.5 w-3.5" />{label}</button>)}</div><div className="max-h-[calc(100vh-12rem)] overflow-auto p-3" id={`inspector-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
    {tab === 'validation' && (workflow.validation_report ? <ValidationViewer report={workflow.validation_report} embedded /> : <Empty text="No validation report was returned." />)}
    {tab === 'explanation' && (workflow.explanation ? <ExplanationViewer explanation={workflow.explanation} embedded /> : <Empty text="No explanation was returned." />)}
    {tab === 'trace' && <div><h2 className="font-bold text-slate-950 dark:text-white">Planner trace</h2><p className="mt-1 text-xs text-slate-500">Deterministic plan metadata returned by the API.</p><div className="mt-3"><JsonViewer value={workflow.visualization_plan?.planner_metadata ?? { message: 'No trace available' }} /></div></div>}
    {tab === 'metadata' && <WorkflowMetadata workflow={workflow} embedded />}
  </div></aside>
}

function Empty({ text }: { text: string }) {
  return <p className="rounded-xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">{text}</p>
}
