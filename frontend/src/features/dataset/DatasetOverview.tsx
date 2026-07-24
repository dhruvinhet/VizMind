import { AlertTriangle, Columns3, Database, Rows3, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import type { DatasetColumn, DatasetPayload } from '../../types/workflow'
import { DataTable } from '../../components/ui/DataTable'
import { Badge } from '../../components/ui/Badge'
import { Panel } from '../../components/ui/Panel'

function qualityPercent(score: number): number {
  return Math.round(score * (score <= 1 ? 100 : 1))
}

export function DatasetOverview({ dataset, compact = false }: { dataset: DatasetPayload; compact?: boolean }) {
  const [search, setSearch] = useState('')
  const columns = useMemo(() => dataset.columns.filter((column) => column.name.toLocaleLowerCase().includes(search.toLocaleLowerCase())), [dataset.columns, search])
  const missing = dataset.profile.missing_value_summary.filter((item) => item.count > 0)
  return <Panel title="Dataset evidence" description={`${dataset.name} · authoritative backend profile`}><div className="mb-5 grid gap-3 grid-cols-3"><Metric icon={Rows3} label="Rows" value={dataset.row_count.toLocaleString()} /><Metric icon={Columns3} label="Columns" value={dataset.column_count.toLocaleString()} /><Metric icon={Database} label="Quality" value={`${qualityPercent(dataset.profile.quality_score)}%`} /></div>
    {missing.length > 0 && <div className="mb-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-900"><p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" />Missing-value warnings</p><p className="mt-1 text-xs">{missing.slice(0, 4).map((item) => `${item.column}: ${Math.round(item.ratio * 100)}%`).join(' · ')}</p></div>}
    <details open={!compact}><summary className="cursor-pointer font-semibold text-slate-900 dark:text-white">Schema and statistics</summary><label className="relative mt-3 block"><span className="sr-only">Filter dataset columns</span><Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" /><input className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm outline-none focus:border-violet-400 dark:border-slate-700 dark:bg-slate-950" onChange={(event) => setSearch(event.target.value)} placeholder="Filter schema" value={search} /></label><div className="mt-3 max-h-80 space-y-2 overflow-auto pr-1">{columns.map((column) => <ColumnSummary column={column} key={column.name} />)}</div></details>
    <details className="mt-4" open={!compact}><summary className="cursor-pointer font-semibold text-slate-900 dark:text-white">Bounded data preview</summary><p className="my-2 text-xs text-slate-500">Rows are paginated in the browser. The workflow response may contain more data than this preview.</p><DataTable caption={`Dataset preview for ${dataset.name}`} columns={dataset.raw_dataframe.columns} rows={dataset.raw_dataframe.rows} /></details>
  </Panel>
}

function ColumnSummary({ column }: { column: DatasetColumn }) {
  return <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-700"><div className="flex flex-wrap items-center justify-between gap-2"><span className="font-semibold text-slate-900 dark:text-white">{column.name}</span><div className="flex gap-1"><Badge tone="info">{column.semantic_type}</Badge><Badge>{column.physical_type}</Badge></div></div><div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500"><span>{column.cardinality.toLocaleString()} unique values</span><span>{column.nullable ? 'Contains missing values' : 'Complete'}</span>{column.unique && <span>Identifier-like</span>}</div>{column.sample_values.length > 0 && <p className="mt-2 truncate text-xs text-slate-500" title={column.sample_values.join(', ')}>Examples: {column.sample_values.slice(0, 4).map(String).join(', ')}</p>}</div>
}

function Metric({ icon: Icon, label, value }: { icon: typeof Rows3; label: string; value: string }) {
  return <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800"><Icon aria-hidden="true" className="mb-2 h-4 w-4 text-violet-600" /><p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 font-semibold text-slate-950 dark:text-white">{value}</p></div>
}
