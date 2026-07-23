import { ArrowLeft, RefreshCw } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { Alert } from '../components/ui/Alert'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { DatasetOverview } from '../features/dataset/DatasetOverview'
import { ExplanationViewer } from '../features/explanation/ExplanationViewer'
import { ValidationViewer } from '../features/validation/ValidationViewer'
import { VisualizationViewer } from '../features/visualization/VisualizationViewer'
import { WorkflowMetadata } from '../features/workflow/WorkflowMetadata'
import { useWorkflowQuery } from '../hooks/useWorkflowApi'
import { normalizeApiError } from '../services/api'

export function WorkflowDetailsPage() {
  const { workflowId = '' } = useParams()
  const query = useWorkflowQuery(workflowId)
  if (query.isPending) return <div className="space-y-5"><Skeleton className="h-24" /><Skeleton className="h-96" /><div className="grid gap-5 lg:grid-cols-2"><Skeleton className="h-72" /><Skeleton className="h-72" /></div></div>
  if (query.error) { const error = normalizeApiError(query.error); return <div className="mx-auto max-w-3xl"><PageHeader title="Workflow unavailable" description="VizMind could not retrieve this workflow." /><Alert title="Request failed" tone="danger">{error.message}</Alert><button className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white" onClick={() => void query.refetch()}><RefreshCw className="h-4 w-4" />Try again</button></div> }
  const workflow = query.data?.workflow
  if (!workflow) return null
  return <div><PageHeader eyebrow="Completed workflow" title={workflow.user_query} description={`Visualization plan: ${workflow.visualization_plan?.recommended_chart ?? 'not available'}`} action={<Link to="/workspace" className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50"><ArrowLeft className="h-4 w-4" />New query</Link>} />
    {workflow.errors.length > 0 && <div className="mb-5"><Alert title="Workflow reported errors" tone="danger">{workflow.errors.map((item) => item.message).join(' ')}</Alert></div>}
    {workflow.renderer_output && workflow.dataset ? <VisualizationViewer output={workflow.renderer_output} dataset={workflow.dataset} /> : <Alert title="Visualization unavailable" tone="warning">The API did not return both a renderer output and dataset.</Alert>}
    <div className="mt-5 grid items-start gap-5 xl:grid-cols-2">{workflow.explanation && <ExplanationViewer explanation={workflow.explanation} />}{workflow.validation_report && <ValidationViewer report={workflow.validation_report} />}</div>
    <div className="mt-5 grid items-start gap-5 xl:grid-cols-[1.4fr_0.6fr]">{workflow.dataset && <DatasetOverview dataset={workflow.dataset} />}<WorkflowMetadata workflow={workflow} /></div>
  </div>
}
