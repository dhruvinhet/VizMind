import { CheckCircle2, FileSpreadsheet, LoaderCircle, RotateCcw, UploadCloud, X, XCircle } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { normalizeApiError } from '../../services/api'
import { useUploadDataset } from '../../hooks/useWorkflowApi'
import { useWorkflowStore } from '../../stores/workflowStore'
import { Alert } from '../../components/ui/Alert'
import { Button } from '../../components/ui/Button'
import { inspectDataset } from '../../utils/datasetPreview'
import { MAX_UPLOAD_FILES, validateDatasetFile, type SupportedFileFormat } from '../../utils/fileValidation'
import { formatFileSize } from '../../utils/format'

const accepted = '.csv,.xlsx,.json,.parquet,.pq'
type QueueStatus = 'validating' | 'uploading' | 'complete' | 'failed' | 'cancelled'

interface QueueItem {
  id: string
  file: File
  status: QueueStatus
  progress: number
  message?: string
}

function fileId(file: File): string {
  return `${file.name}-${file.size}-${file.lastModified}`
}

export function UploadDropzone() {
  const inputRef = useRef<HTMLInputElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const [dragging, setDragging] = useState(false)
  const [queue, setQueue] = useState<QueueItem[]>([])
  const upload = useUploadDataset()
  const setPreview = useWorkflowStore((state) => state.setPreview)
  const navigate = useNavigate()

  const update = (id: string, changes: Partial<QueueItem>) => setQueue((items) => items.map((item) => item.id === id ? { ...item, ...changes } : item))

  const uploadOne = async (file: File) => {
    const id = fileId(file)
    update(id, { status: 'validating', progress: 0, message: undefined })
    const validation = await validateDatasetFile(file)
    if (!validation.format || validation.errors.length > 0) {
      update(id, { status: 'failed', message: validation.errors.join(' ') })
      return
    }
    const controller = new AbortController()
    abortRef.current = controller
    update(id, { status: 'uploading', progress: 1, message: validation.warnings[0] })
    try {
      const [preview, result] = await Promise.all([
        inspectDataset(file, validation.format as SupportedFileFormat),
        upload.mutateAsync({ file, signal: controller.signal, onProgress: (progress) => update(id, { progress }) }),
      ])
      setPreview(result.upload_id, preview)
      update(id, { status: 'complete', progress: 100, message: preview.warnings[0] })
    } catch (reason) {
      const error = normalizeApiError(reason)
      update(id, { status: error.category === 'cancelled' ? 'cancelled' : 'failed', message: error.message })
    } finally {
      if (abortRef.current === controller) abortRef.current = null
    }
  }

  const selectFiles = async (files: File[]) => {
    const unique = files.filter((file, index) => files.findIndex((candidate) => fileId(candidate) === fileId(file)) === index).slice(0, MAX_UPLOAD_FILES)
    const additions = unique.map((file) => ({ id: fileId(file), file, status: 'validating' as const, progress: 0 }))
    setQueue((current) => [...current.filter((item) => !additions.some((next) => next.id === item.id)), ...additions])
    for (const file of unique) await uploadOne(file)
  }

  const choose = (files: FileList | null) => {
    if (!files) return
    void selectFiles(Array.from(files))
    if (inputRef.current) inputRef.current.value = ''
  }

  const completed = queue.filter((item) => item.status === 'complete').length
  return <div className="space-y-4">
    <input aria-label="Choose datasets" className="sr-only" multiple ref={inputRef} type="file" accept={accepted} onChange={(event) => choose(event.target.files)} />
    <button type="button" onClick={() => inputRef.current?.click()} onDragEnter={(event) => { event.preventDefault(); setDragging(true) }} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={(event) => { if (event.currentTarget.contains(event.relatedTarget as Node)) return; setDragging(false) }} onDrop={(event) => { event.preventDefault(); setDragging(false); choose(event.dataTransfer.files) }} className={`group flex min-h-64 w-full flex-col items-center justify-center rounded-3xl border-2 border-dashed p-8 text-center outline-none transition focus-visible:ring-2 focus-visible:ring-violet-500 ${dragging ? 'border-violet-500 bg-violet-50 dark:bg-violet-950/30' : 'border-slate-300 bg-slate-50 hover:border-violet-400 hover:bg-violet-50/50 dark:border-slate-700 dark:bg-slate-900'}`}>
      <span className="mb-5 grid h-14 w-14 place-items-center rounded-2xl bg-violet-600 text-white shadow-lg shadow-violet-600/20"><UploadCloud aria-hidden="true" className="h-7 w-7" /></span>
      <span className="text-lg font-semibold text-slate-950 dark:text-white">Drop one or more datasets</span>
      <span className="mt-2 text-sm text-slate-500">CSV, JSON, XLSX, or Parquet · up to 25 MB each</span>
      <span className="mt-5 inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"><FileSpreadsheet className="h-4 w-4" />Validated before upload</span>
    </button>
    {queue.length > 0 && <section aria-label="Upload queue" className="space-y-2">{queue.map((item) => <QueueRow item={item} key={item.id} onCancel={() => abortRef.current?.abort()} onRetry={() => void uploadOne(item.file)} onRemove={() => setQueue((items) => items.filter((entry) => entry.id !== item.id))} />)}</section>}
    {queue.length > MAX_UPLOAD_FILES && <Alert title="Upload limit" tone="warning">Only the first {MAX_UPLOAD_FILES} files are accepted at once.</Alert>}
    {completed > 0 && <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-emerald-50 p-4 text-emerald-950"><p className="text-sm font-semibold">{completed} {completed === 1 ? 'dataset is' : 'datasets are'} ready for inspection.</p><Button onClick={() => navigate('/workspace')}>Open data workspace</Button></div>}
  </div>
}

function QueueRow({ item, onCancel, onRetry, onRemove }: { item: QueueItem; onCancel: () => void; onRetry: () => void; onRemove: () => void }) {
  const Icon = item.status === 'complete' ? CheckCircle2 : item.status === 'failed' ? XCircle : item.status === 'uploading' || item.status === 'validating' ? LoaderCircle : X
  return <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900"><div className="flex items-center gap-3"><Icon aria-hidden="true" className={`h-5 w-5 shrink-0 ${item.status === 'complete' ? 'text-emerald-600' : item.status === 'failed' ? 'text-rose-600' : item.status === 'cancelled' ? 'text-slate-400' : 'animate-spin text-violet-600'}`} /><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-900 dark:text-white">{item.file.name}</p><p className="text-xs text-slate-500">{formatFileSize(item.file.size)} · {item.status}</p></div>{item.status === 'uploading' && <Button aria-label={`Cancel ${item.file.name}`} onClick={onCancel} size="sm" variant="ghost"><X className="h-4 w-4" /></Button>}{(item.status === 'failed' || item.status === 'cancelled') && <Button onClick={onRetry} size="sm" variant="secondary"><RotateCcw className="h-3.5 w-3.5" />Retry</Button>}{item.status === 'complete' && <Button aria-label={`Remove ${item.file.name} from queue`} onClick={onRemove} size="sm" variant="ghost"><X className="h-4 w-4" /></Button>}</div>{item.status === 'uploading' && <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label={`Upload progress for ${item.file.name}`} aria-valuenow={item.progress} aria-valuemin={0} aria-valuemax={100}><div className="h-full rounded-full bg-violet-600 transition-[width]" style={{ width: `${item.progress}%` }} /></div>}{item.message && <p className={`mt-2 text-xs ${item.status === 'failed' ? 'text-rose-700' : 'text-slate-500'}`}>{item.message}</p>}</div>
}
