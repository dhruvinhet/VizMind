import { Database, FilePlus2, Search, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useWorkflowStore } from '../../stores/workflowStore'
import { formatFileSize } from '../../utils/format'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { DataTable } from '../../components/ui/DataTable'

export function DatasetWorkspace() {
  const upload = useWorkflowStore((state) => state.upload)
  const uploads = useWorkflowStore((state) => state.uploads)
  const previews = useWorkflowStore((state) => state.previews)
  const setUpload = useWorkflowStore((state) => state.setUpload)
  const removeUpload = useWorkflowStore((state) => state.removeUpload)
  const [search, setSearch] = useState('')
  const preview = upload ? previews[upload.upload_id] : undefined
  const matchingColumns = useMemo(() => preview?.columns.filter((column) => column.toLocaleLowerCase().includes(search.toLocaleLowerCase())) ?? [], [preview, search])

  return (
    <aside aria-label="Data workspace" className="flex min-h-0 flex-col rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="border-b border-slate-100 p-4 dark:border-slate-800">
        <div className="flex items-center justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[0.18em] text-violet-600">Data workspace</p><h2 className="mt-1 font-bold text-slate-950 dark:text-white">Datasets</h2></div><Link aria-label="Upload another dataset" className="rounded-lg p-2 text-slate-500 hover:bg-violet-50 hover:text-violet-700" to="/upload"><FilePlus2 className="h-4 w-4" /></Link></div>
        <div className="mt-3 space-y-2">{uploads.map((item) => <div className={`group flex items-center gap-2 rounded-xl border p-2 ${upload?.upload_id === item.upload_id ? 'border-violet-300 bg-violet-50 dark:border-violet-800 dark:bg-violet-950/40' : 'border-transparent bg-slate-50 dark:bg-slate-800'}`} key={item.upload_id}><button className="min-w-0 flex-1 text-left" onClick={() => setUpload(item)}><span className="block truncate text-sm font-semibold text-slate-900 dark:text-white">{item.filename}</span><span className="text-[11px] text-slate-500">{item.format.toUpperCase()} · {formatFileSize(item.size_bytes)}</span></button><button aria-label={`Forget ${item.filename}`} className="rounded p-1 text-slate-400 opacity-0 hover:bg-white hover:text-rose-600 focus:opacity-100 group-hover:opacity-100" onClick={() => removeUpload(item.upload_id)}><Trash2 className="h-3.5 w-3.5" /></button></div>)}</div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto p-4">
        {!preview ? <div className="rounded-xl border border-dashed border-slate-300 p-4 text-center"><Database className="mx-auto h-5 w-5 text-slate-400" /><p className="mt-2 text-xs text-slate-500">A schema preview is unavailable for this restored upload. Run a workflow to retrieve the authoritative profile.</p></div> : <>
          <label className="relative block"><span className="sr-only">Search columns</span><Search aria-hidden="true" className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" /><input className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100 dark:border-slate-700 dark:bg-slate-950" onChange={(event) => setSearch(event.target.value)} placeholder="Search columns" value={search} /></label>
          <ul className="mt-3 space-y-2" aria-label="Preview schema">{matchingColumns.map((column) => <li className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800" key={column}><span className="truncate text-xs font-semibold" title={column}>{column}</span><Badge>{preview.inferredTypes[column] ?? 'unknown'}</Badge></li>)}</ul>
          {preview.warnings.map((warning) => <p className="mt-3 rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-900 dark:bg-amber-950/30 dark:text-amber-100" key={warning}>{warning}</p>)}
          {preview.rows.length > 0 && <details className="mt-4"><summary className="cursor-pointer text-xs font-bold text-violet-700">Sample rows</summary><div className="mt-3"><DataTable caption={`Browser preview of ${preview.filename}`} columnLimit={4} columns={preview.columns} limit={5} rows={preview.rows} /></div></details>}
        </>}
      </div>
      <div className="border-t border-slate-100 p-3 text-center dark:border-slate-800"><Button onClick={() => upload && removeUpload(upload.upload_id)} size="sm" variant="ghost" disabled={!upload}><Trash2 className="h-3.5 w-3.5" />Clear active dataset</Button><p className="mt-1 text-[10px] text-slate-400">Clears local session metadata; server retention still applies.</p></div>
    </aside>
  )
}
