import { Columns3, Database, Rows3 } from 'lucide-react'
import type { DatasetPayload } from '../../types/workflow'
import { DataTable } from '../../components/ui/DataTable'
import { Panel } from '../../components/ui/Panel'

export function DatasetOverview({ dataset }: { dataset: DatasetPayload }) {
  return <Panel title="Dataset" description={dataset.name}><div className="mb-5 grid gap-3 sm:grid-cols-3"><Metric icon={Rows3} label="Rows" value={dataset.row_count.toLocaleString()} /><Metric icon={Columns3} label="Columns" value={dataset.column_count.toLocaleString()} /><Metric icon={Database} label="Quality" value={`${Math.round(dataset.profile.quality_score * (dataset.profile.quality_score <= 1 ? 100 : 1))}%`} /></div><DataTable columns={dataset.raw_dataframe.columns} rows={dataset.raw_dataframe.rows} /></Panel>
}

function Metric({ icon: Icon, label, value }: { icon: typeof Rows3; label: string; value: string }) {
  return <div className="rounded-xl bg-slate-50 p-3"><Icon className="mb-2 h-4 w-4 text-blue-600" /><p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 font-semibold text-slate-950">{value}</p></div>
}
