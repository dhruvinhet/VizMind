import { CheckCircle2, Clock3, FileCheck2, Settings2, Sparkles } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiErrorAlert } from '../components/feedback/ApiErrorAlert'
import { WorkflowProgress } from '../components/feedback/WorkflowProgress'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { DatasetWorkspace } from '../features/dataset/DatasetWorkspace'
import { QueryEditor } from '../features/query/QueryEditor'
import { useExecuteWorkflow } from '../hooks/useWorkflowApi'
import { normalizeApiError } from '../services/api'
import { useWorkflowStore } from '../stores/workflowStore'
import { formatDateTime } from '../utils/format'
import { suggestedQuestions } from '../utils/promptSuggestions'

export function WorkspacePage() {
  const upload = useWorkflowStore((state) => state.upload)
  const preview = useWorkflowStore((state) => upload ? state.previews[upload.upload_id] : undefined)
  const history = useWorkflowStore((state) => state.history)
  const execute = useExecuteWorkflow()
  const controller = useRef<AbortController | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const [sheetName, setSheetName] = useState('')
  const [startedAt, setStartedAt] = useState(0)
  const [lastQuery, setLastQuery] = useState('')
  const [draft, setDraft] = useState('')
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const refinement = searchParams.get('query') ?? ''
  useEffect(() => { setConfirmed(false); setSheetName('') }, [upload?.upload_id])
  const relatedHistory = history.filter((item) => !upload || !item.uploadId || item.uploadId === upload.upload_id).slice(0, 8)
  const suggestions = useMemo(() => suggestedQuestions(preview), [preview])

  if (!upload) return <Navigate replace to="/upload" />

  const run = async (query: string) => {
    const next = new AbortController()
    controller.current = next
    setLastQuery(query)
    setStartedAt(Date.now())
    try {
      const result = await execute.mutateAsync({ uploadId: upload.upload_id, query, sheetName: sheetName.trim() || null, signal: next.signal })
      navigate(`/workflows/${result.workflow.workflow_id}`)
    } finally {
      if (controller.current === next) controller.current = null
    }
  }
  const error = execute.error ? normalizeApiError(execute.error) : null

  return <div className="-mx-2 sm:-mx-3">
    <header className="mb-5 flex flex-wrap items-center justify-between gap-3 px-2 sm:px-3"><div><p className="text-xs font-bold uppercase tracking-[0.2em] text-violet-600">Intelligent visualization workspace</p><h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-950 dark:text-white">Ask, validate, understand</h1></div><Badge tone={confirmed ? 'success' : 'warning'}>{confirmed ? 'Dataset confirmed' : 'Review dataset first'}</Badge></header>
    <div className="grid min-w-0 gap-4 xl:grid-cols-[17rem_minmax(24rem,1fr)_19rem] 2xl:grid-cols-[19rem_minmax(30rem,1fr)_22rem]">
      <DatasetWorkspace />
      <main aria-label="Analysis conversation" className="min-w-0 rounded-2xl border border-slate-200 bg-slate-50/70 p-3 sm:p-5 dark:border-slate-800 dark:bg-slate-900/40">
        <div className="space-y-3">{relatedHistory.length === 0 ? <div className="flex min-h-56 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center dark:border-slate-700 dark:bg-slate-900"><span className="grid h-12 w-12 place-items-center rounded-2xl bg-violet-100 text-violet-700 dark:bg-violet-950"><Sparkles className="h-6 w-6" /></span><h2 className="mt-4 text-lg font-bold text-slate-950 dark:text-white">Start a conversation with your data</h2><p className="mt-2 max-w-md text-sm leading-6 text-slate-500">Review the schema, confirm the source, then ask a focused analytical question. VizMind will show the evidence behind its chart.</p></div> : relatedHistory.slice().reverse().map((item) => <button className="ml-auto block max-w-[85%] rounded-2xl rounded-br-md bg-slate-950 px-4 py-3 text-left text-sm text-white hover:bg-violet-950" key={item.workflowId} onClick={() => navigate(`/workflows/${item.workflowId}`)}><span className="block">{item.query}</span><span className="mt-1 flex items-center gap-1 text-[10px] text-slate-300"><Clock3 className="h-3 w-3" />{formatDateTime(item.createdAt)} · {item.chartType}</span></button>)}</div>
        <div className="sticky bottom-3 mt-5 space-y-3">{execute.isPending && <WorkflowProgress startedAt={startedAt} onCancel={() => controller.current?.abort()} />}{error && <ApiErrorAlert error={error} onRetry={() => void run(lastQuery)} onViewWorkflow={error.workflowId ? () => navigate(`/workflows/${error.workflowId}`) : undefined} />}<QueryEditor disabled={!confirmed} initialValue={draft || refinement} onSubmit={(query) => { setDraft(''); void run(query) }} pending={execute.isPending} suggestions={suggestions} /></div>
      </main>
      <aside aria-label="Workflow configuration" className="space-y-4">
        <Card className="p-4"><div className="flex items-center gap-2"><FileCheck2 className="h-5 w-5 text-emerald-600" /><div className="min-w-0"><h2 className="truncate font-bold text-slate-950 dark:text-white">{upload.filename}</h2><p className="text-xs text-slate-500">{upload.format.toUpperCase()} · API signature verified</p></div></div>{preview && <dl className="mt-4 grid grid-cols-2 gap-2 text-xs"><div className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800"><dt className="text-slate-500">Preview fields</dt><dd className="mt-1 font-bold">{preview.columns.length || 'Pending'}</dd></div><div className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800"><dt className="text-slate-500">Preview rows</dt><dd className="mt-1 font-bold">{preview.rows.length || 'Pending'}</dd></div></dl>}</Card>
        <Card className="p-4"><h2 className="flex items-center gap-2 font-bold text-slate-950 dark:text-white"><Settings2 className="h-4 w-4 text-violet-600" />Run configuration</h2>{upload.format === 'xlsx' && <label className="mt-4 block"><span className="text-xs font-semibold text-slate-700 dark:text-slate-200">Sheet name <span className="font-normal text-slate-400">(optional)</span></span><input className="mt-1.5 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-violet-400 dark:border-slate-700 dark:bg-slate-950" maxLength={255} onChange={(event) => setSheetName(event.target.value)} placeholder="First visible sheet" value={sheetName} /><p className="mt-1 text-[10px] leading-4 text-slate-500">Automatic sheet discovery is not exposed by the current API. Enter the exact workbook sheet if needed.</p></label>}<label className="mt-4 flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-3 dark:border-slate-700"><input className="mt-0.5 h-4 w-4 accent-violet-600" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} type="checkbox" /><span className="text-xs leading-5 text-slate-600 dark:text-slate-300"><strong className="block text-slate-900 dark:text-white">I reviewed this dataset</strong>I confirm the selected file and available schema are appropriate for this question.</span></label>{confirmed && <p className="mt-3 flex items-center gap-2 text-xs font-semibold text-emerald-700"><CheckCircle2 className="h-4 w-4" />Ready for AI analysis</p>}</Card>
        <Card className="p-4"><h2 className="font-bold text-slate-950 dark:text-white">Prompt history</h2><div className="mt-3 space-y-1">{relatedHistory.length ? relatedHistory.slice(0, 4).map((item) => <Button className="w-full justify-start truncate" key={item.workflowId} onClick={() => setDraft(item.query)} size="sm" variant="ghost">{item.query}</Button>) : <p className="text-xs text-slate-500">Questions from this dataset will appear here.</p>}</div></Card>
      </aside>
    </div>
  </div>
}
