import { ArrowLeft, FileCheck2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { QueryEditor } from '../features/query/QueryEditor'
import { useExecuteWorkflow } from '../hooks/useWorkflowApi'
import { normalizeApiError } from '../services/api'
import { useUiStore } from '../stores/uiStore'
import { useWorkflowStore } from '../stores/workflowStore'

export function WorkspacePage() {
  const upload = useWorkflowStore((state) => state.upload)
  const execute = useExecuteWorkflow()
  const setLoading = useUiStore((state) => state.setLoading)
  const navigate = useNavigate()
  const run = async (query: string) => {
    if (!upload) return
    setLoading('Profiling data and building your visualization')
    try { const result = await execute.mutateAsync({ uploadId: upload.upload_id, query }); navigate(`/workflows/${result.workflow.workflow_id}`) } finally { setLoading(null) }
  }
  const error = execute.error ? normalizeApiError(execute.error) : null
  if (!upload) return <div className="mx-auto max-w-3xl"><PageHeader eyebrow="Workspace" title="Start with a dataset" description="The workspace needs an uploaded dataset before it can run a query." /><Alert title="No active dataset" tone="warning">Upload a CSV, Excel workbook, or JSON file to continue.</Alert><Link className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white" to="/upload">Go to upload<ArrowLeft className="h-4 w-4 rotate-180" /></Link></div>
  return <div className="mx-auto max-w-5xl"><PageHeader eyebrow="Step 2" title="Ask your data" description="Describe the analytical outcome. The workflow engine handles intent, planning, validation, explanation, and rendering." /><Card className="mb-5 flex flex-wrap items-center justify-between gap-4 p-4"><div className="flex min-w-0 items-center gap-3"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><FileCheck2 className="h-5 w-5" /></span><div className="min-w-0"><p className="truncate font-semibold text-slate-950">{upload.filename}</p><p className="text-sm text-slate-500">{(upload.size_bytes / 1024).toFixed(1)} KB · {upload.format.toUpperCase()}</p></div></div><Badge tone="success">Ready</Badge></Card><QueryEditor pending={execute.isPending} onSubmit={(query) => void run(query)} />{error && <div className="mt-5"><Alert title="Workflow failed" tone="danger">{error.message}</Alert></div>}</div>
}
