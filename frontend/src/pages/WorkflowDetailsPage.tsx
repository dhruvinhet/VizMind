import { ArrowLeft, Copy, RefreshCw, RotateCcw, Share2, Sparkles } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiErrorAlert } from '../components/feedback/ApiErrorAlert'
import { ErrorBoundary } from '../components/feedback/ErrorBoundary'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { DatasetOverview } from '../features/dataset/DatasetOverview'
import { VisualizationViewer } from '../features/visualization/VisualizationViewer'
import { ResultInspector } from '../features/workflow/ResultInspector'
import { useWorkflowQuery } from '../hooks/useWorkflowApi'
import { normalizeApiError } from '../services/api'

function percent(value: number | undefined): string {
  if (value === undefined) return 'Unavailable'
  return `${Math.round(value * (value <= 1 ? 100 : 1))}%`
}

export function WorkflowDetailsPage() {
  const { workflowId = '' } = useParams()
  const query = useWorkflowQuery(workflowId)
  const navigate = useNavigate()
  if (query.isPending) return <div aria-busy="true" aria-label="Loading workflow" className="space-y-5"><Skeleton className="h-24" /><div className="grid gap-4 xl:grid-cols-[18rem_minmax(0,1fr)_20rem]"><Skeleton className="h-[36rem]" /><Skeleton className="h-[36rem]" /><Skeleton className="h-[36rem]" /></div></div>
  if (query.error) {
    const error = normalizeApiError(query.error)
    return <div className="mx-auto max-w-3xl"><PageHeader title="Workflow unavailable" description="VizMind could not retrieve this workflow. Persisted browser history was kept." /><ApiErrorAlert error={error} onRetry={() => void query.refetch()} /><Button className="mt-4" onClick={() => navigate('/workspace')} variant="secondary"><ArrowLeft className="h-4 w-4" />Return to workspace</Button></div>
  }
  const workflow = query.data?.workflow
  if (!workflow) return <Alert title="Empty workflow response" tone="warning">The API returned no workflow data.</Alert>
  const validation = workflow.validation_report
  const canRender = workflow.status === 'completed' && Boolean(workflow.renderer_output && workflow.dataset && validation?.is_valid)
  const share = () => void navigator.clipboard?.writeText(window.location.href)
  const refine = () => navigate(`/workspace?query=${encodeURIComponent(workflow.user_query)}`)

  return <div>
    <PageHeader eyebrow={`${workflow.status} workflow`} title={workflow.user_query} description={`Plan: ${workflow.visualization_plan?.visualization_id ?? workflow.visualization_plan?.recommended_chart ?? 'unavailable'} · ${workflow.execution_metadata.duration_ms == null ? 'duration unavailable' : `${workflow.execution_metadata.duration_ms.toFixed(0)} ms`}`} action={<div className="flex flex-wrap gap-2"><Button onClick={share} variant="secondary"><Share2 className="h-4 w-4" />Copy link</Button><Button onClick={refine}><Sparkles className="h-4 w-4" />Refine</Button></div>} />
    {workflow.errors.length > 0 && <div className="mb-4"><Alert title="Workflow reported errors" tone="danger"><ul className="list-disc space-y-1 pl-4">{workflow.errors.map((item) => <li key={`${item.stage}-${item.code}`}><strong>{item.stage}:</strong> {item.message} <code className="text-xs">({item.code})</code>{item.details.length > 0 && <span className="block text-sm">Fields or rules: {item.details.join(', ')}</span>}</li>)}</ul><Button className="mt-3" onClick={refine} size="sm"><RotateCcw className="h-3.5 w-3.5" />Retry with this question</Button></Alert></div>}
    <section aria-label="Result summary" className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Summary label="Status" value={workflow.status} tone={workflow.status === 'completed' ? 'success' : workflow.status === 'failed' ? 'danger' : 'warning'} /><Summary label="Plan confidence" value={percent(workflow.visualization_plan?.confidence)} /><Summary label="Validation" value={percent(validation?.overall_score)} tone={validation?.is_valid ? 'success' : 'danger'} /><Summary label="Coverage" value={workflow.dataset ? `${workflow.dataset.row_count.toLocaleString()} rows` : 'Unavailable'} /></section>
    <div className="grid min-w-0 items-start gap-4 xl:grid-cols-[14rem_minmax(0,1fr)_17rem] 2xl:grid-cols-[19rem_minmax(0,1fr)_22rem]">
      <div className="min-w-0">{workflow.dataset ? <DatasetOverview compact dataset={workflow.dataset} /> : <Alert title="Dataset unavailable" tone="warning">No dataset artifact was retained for this workflow.</Alert>}</div>
      <main className="min-w-0 space-y-4" aria-label="Workflow result">
        <Card className="p-4"><h2 className="font-bold text-slate-950 dark:text-white">Result summary</h2><p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-300">{workflow.explanation?.summary ?? 'The API did not return a narrative summary.'}</p><div className="mt-3 grid gap-2 sm:grid-cols-2"><Info label="Assumptions" value={workflow.explanation?.warnings.join(' ') || workflow.visualization_plan?.warnings.join(' ') || 'No explicit assumptions were returned.'} /><Info label="Alternative charts" value={workflow.visualization_plan?.recommendations?.slice(1).map((item) => item.display_name).join(', ') || 'No compatible alternative was returned.'} /></div></Card>
        {canRender && workflow.renderer_output && workflow.dataset && validation ? <ErrorBoundary compact resetKey={workflow.workflow_id} title="The visualization could not load"><VisualizationViewer dataset={workflow.dataset} output={workflow.renderer_output} recommendations={workflow.visualization_plan?.recommendations} validation={validation} /></ErrorBoundary> : <Alert title={validation?.is_valid === false ? 'Invalid visualization blocked' : 'Visualization unavailable'} tone={validation?.is_valid === false ? 'danger' : 'warning'}>{validation?.is_valid === false ? <div><p>Validation found errors, so the renderer output is deliberately not displayed.</p><ul className="mt-2 list-disc space-y-2 pl-5">{validation.errors.map((issue) => <li key={issue.rule_id}><strong>{issue.message}</strong>{issue.suggested_fix && <span className="block text-sm">Suggested correction: {issue.suggested_fix}</span>}</li>)}</ul></div> : `This ${workflow.status} workflow did not return a complete validated visualization.`}</Alert>}
        <div className="flex flex-wrap gap-2"><Button onClick={() => void navigator.clipboard?.writeText(workflow.explanation?.summary ?? workflow.user_query)} variant="secondary"><Copy className="h-4 w-4" />Copy result</Button><Button onClick={() => void query.refetch()} variant="ghost"><RefreshCw className="h-4 w-4" />Refresh</Button><Link className="inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-100" to="/workspace"><ArrowLeft className="h-4 w-4" />New question</Link></div>
      </main>
      <ResultInspector workflow={workflow} />
    </div>
  </div>
}

function Summary({ label, value, tone = 'neutral' }: { label: string; value: string; tone?: 'neutral' | 'success' | 'warning' | 'danger' }) {
  return <Card className="p-3"><p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{label}</p><div className="mt-2"><Badge tone={tone}>{value}</Badge></div></Card>
}

function Info({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800"><p className="font-bold text-slate-900 dark:text-white">{label}</p><p className="mt-1 leading-5 text-slate-500 dark:text-slate-300">{value}</p></div>
}
