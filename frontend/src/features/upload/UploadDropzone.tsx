import { FileSpreadsheet, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { normalizeApiError } from '../../services/api'
import { useUploadDataset } from '../../hooks/useWorkflowApi'
import { useUiStore } from '../../stores/uiStore'
import { Alert } from '../../components/ui/Alert'

const accepted = '.csv,.xlsx,.xls,.json'

export function UploadDropzone() {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const upload = useUploadDataset()
  const navigate = useNavigate()
  const setLoading = useUiStore((state) => state.setLoading)
  const submit = async (file?: File) => {
    if (!file) return
    setLoading(`Uploading ${file.name}`)
    try { await upload.mutateAsync(file); navigate('/workspace') } finally { setLoading(null) }
  }
  const error = upload.error ? normalizeApiError(upload.error) : null
  return <div className="space-y-4">
    <input aria-label="Choose dataset" className="sr-only" ref={inputRef} type="file" accept={accepted} onChange={(event) => void submit(event.target.files?.[0])} />
    <button type="button" onClick={() => inputRef.current?.click()} onDragEnter={(event) => { event.preventDefault(); setDragging(true) }} onDragOver={(event) => event.preventDefault()} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); void submit(event.dataTransfer.files[0]) }} className={`group flex min-h-64 w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition ${dragging ? 'border-blue-500 bg-blue-50' : 'border-slate-300 bg-slate-50 hover:border-blue-400 hover:bg-blue-50/50'}`}>
      <span className="mb-5 grid h-14 w-14 place-items-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-600/20"><UploadCloud className="h-7 w-7" /></span><span className="text-lg font-semibold text-slate-950">Drop your dataset here</span><span className="mt-2 text-sm text-slate-500">or click to browse CSV, Excel, or JSON</span><span className="mt-5 inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600"><FileSpreadsheet className="h-4 w-4" />Temporary processing only</span>
    </button>
    {error && <Alert title="Upload failed" tone="danger">{error.message}</Alert>}
  </div>
}
