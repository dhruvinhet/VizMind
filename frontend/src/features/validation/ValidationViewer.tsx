import { CheckCircle2, ShieldCheck } from 'lucide-react'
import type { ValidationIssue, ValidationReportPayload } from '../../types/workflow'
import { Badge } from '../../components/ui/Badge'
import { Panel } from '../../components/ui/Panel'

export function ValidationViewer({ report }: { report: ValidationReportPayload }) {
  const issues = [...report.errors, ...report.warnings, ...report.recommendations]
  return <Panel title="Validation" description="Quality and integrity checks from the framework" action={<Badge tone={report.is_valid ? 'success' : 'danger'}>{report.is_valid ? 'Passed' : 'Needs attention'}</Badge>}><div className="flex items-center gap-4 rounded-xl bg-slate-50 p-4"><span className={`grid h-12 w-12 place-items-center rounded-xl ${report.is_valid ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}`}>{report.is_valid ? <CheckCircle2 /> : <ShieldCheck />}</span><div><p className="text-2xl font-bold text-slate-950">{Math.round(report.overall_score * (report.overall_score <= 1 ? 100 : 1))}%</p><p className="text-xs font-medium uppercase tracking-wide text-slate-500">Overall score</p></div><div className="ml-auto text-right text-sm text-slate-500"><p>{report.validation_metadata.rules_passed} rules passed</p><p>{report.validation_metadata.total_issues} issues found</p></div></div>{issues.length === 0 ? <p className="mt-5 text-sm text-slate-600">No validation issues were reported.</p> : <div className="mt-5 space-y-3">{issues.map((issue, index) => <Issue issue={issue} key={`${issue.rule_id}-${index}`} />)}</div>}</Panel>
}

function Issue({ issue }: { issue: ValidationIssue }) {
  const tone = issue.severity === 'error' ? 'danger' : issue.severity === 'warning' ? 'warning' : 'info'
  return <div className="rounded-xl border border-slate-200 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><p className="font-semibold text-slate-900">{issue.message}</p><Badge tone={tone}>{issue.severity}</Badge></div>{issue.suggested_fix && <p className="mt-2 text-sm text-slate-600">{issue.suggested_fix}</p>}</div>
}
