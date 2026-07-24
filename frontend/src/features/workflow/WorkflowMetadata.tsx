import type { WorkflowPayload } from '../../types/workflow'
import { CodeViewer } from '../../components/ui/CodeViewer'
import { Panel } from '../../components/ui/Panel'
import { StatusIndicator } from '../../components/ui/StatusIndicator'

export function WorkflowMetadata({ workflow, embedded = false }: { workflow: WorkflowPayload; embedded?: boolean }) {
  const metadata = workflow.execution_metadata
  const rows = [['Status', <StatusIndicator status={workflow.status} />], ['Workflow ID', <CodeViewer>{workflow.workflow_id}</CodeViewer>], ['Renderer', workflow.renderer_name], ['Duration', metadata.duration_ms == null ? '—' : `${metadata.duration_ms.toFixed(0)} ms`], ['Framework', metadata.framework_version], ['Stages', metadata.completed_stages.join(' → ') || '—']]
  const content = <dl className="divide-y divide-slate-100 dark:divide-slate-800">{rows.map(([label, value]) => <div className="grid grid-cols-[6rem_1fr] gap-3 py-3 text-xs" key={String(label)}><dt className="text-slate-500">{label}</dt><dd className="min-w-0 break-words font-medium text-slate-800 dark:text-slate-200">{value}</dd></div>)}</dl>
  if (embedded) return <section><h2 className="font-bold text-slate-950 dark:text-white">Workflow details</h2>{content}</section>
  return <Panel title="Workflow metadata" description="Execution details from the backend">{content}</Panel>
}
