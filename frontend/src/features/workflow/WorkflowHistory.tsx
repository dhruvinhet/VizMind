import { Clock3 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge } from '../../components/ui/Badge'
import { Card } from '../../components/ui/Card'
import { useWorkflowStore } from '../../stores/workflowStore'
import { formatDateTime } from '../../utils/format'

export function WorkflowHistory() {
  const history = useWorkflowStore((state) => state.history)
  if (!history.length) return <Card className="p-6 text-center"><Clock3 className="mx-auto h-7 w-7 text-slate-300" /><p className="mt-3 font-medium text-slate-700">No workflows in this session</p><p className="mt-1 text-sm text-slate-500">Your completed analyses will appear here.</p></Card>
  return <div className="space-y-3">{history.map((item) => <Link to={`/workflows/${item.workflowId}`} key={item.workflowId} className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-md"><div className="min-w-0"><p className="truncate font-medium text-slate-950">{item.query}</p><p className="mt-1 text-xs text-slate-500">{formatDateTime(item.createdAt)}</p></div><Badge tone={item.status === 'completed' ? 'success' : item.status === 'failed' ? 'danger' : 'warning'}>{item.chartType}</Badge></Link>)}</div>
}
