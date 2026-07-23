import type { WorkflowPayload } from '../../types/workflow'
import { CodeViewer } from '../../components/ui/CodeViewer'
import { Panel } from '../../components/ui/Panel'
import { StatusIndicator } from '../../components/ui/StatusIndicator'

export function WorkflowMetadata({ workflow }: { workflow: WorkflowPayload }) {
  const metadata = workflow.execution_metadata
  const rows = [['Status', <StatusIndicator status={workflow.status} />], ['Workflow ID', <CodeViewer>{workflow.workflow_id}</CodeViewer>], ['Renderer', workflow.renderer_name], ['Duration', metadata.duration_ms == null ? '—' : `${metadata.duration_ms.toFixed(0)} ms`], ['Framework', metadata.framework_version], ['Stages', metadata.completed_stages.join(' → ') || '—']]
  return <Panel title="Workflow metadata" description="Execution details from the backend"><dl className="divide-y divide-slate-100">{rows.map(([label, value]) => <div className="grid grid-cols-[7rem_1fr] gap-4 py-3 text-sm" key={String(label)}><dt className="text-slate-500">{label}</dt><dd className="min-w-0 break-words font-medium text-slate-800">{value}</dd></div>)}</dl></Panel>
}
