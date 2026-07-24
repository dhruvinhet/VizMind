import { ArrowRight, ChartNoAxesCombined, Database, ShieldCheck, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { WorkflowHistory } from '../features/workflow/WorkflowHistory'
import { useWorkflowStore } from '../stores/workflowStore'

export function DashboardPage() {
  const upload = useWorkflowStore((state) => state.upload)
  return <div><section className="relative mb-10 overflow-hidden rounded-3xl bg-slate-950 px-6 py-10 text-white sm:px-10 sm:py-14"><div className="absolute -right-24 -top-28 h-72 w-72 rounded-full bg-blue-600/30 blur-3xl" /><div className="relative max-w-3xl"><p className="mb-4 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.22em] text-blue-300"><Sparkles className="h-4 w-4" />AI-assisted visualization workflow</p><h1 className="text-4xl font-bold leading-tight tracking-tight sm:text-6xl">Turn questions into clear, validated visuals.</h1><p className="mt-5 max-w-2xl text-base leading-7 text-slate-300 sm:text-lg">Upload a dataset, describe what you want to understand, and inspect every decision behind the result.</p><Link to={upload ? '/workspace' : '/upload'} className="mt-8 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 font-semibold text-white shadow-lg shadow-blue-950 transition hover:bg-blue-500">{upload ? 'Continue in workspace' : 'Upload a dataset'}<ArrowRight className="h-4 w-4" /></Link></div></section>
    <div className="grid gap-4 md:grid-cols-3"><Value icon={Database} title="Your data, profiled" text="Review shape, quality, and a preview before interpreting the result." /><Value icon={ChartNoAxesCombined} title="Renderer-ready output" text="Charts are displayed from deterministic specifications returned by the API." /><Value icon={ShieldCheck} title="Decisions you can audit" text="Validation, explanations, and workflow metadata stay beside every visual." /></div>
    <section className="mt-10"><PageHeader eyebrow="Your workspace" title="Recent workflows" description="Completed workflow identifiers persist in this browser and recover after refresh." /><WorkflowHistory /></section>
  </div>
}

function Value({ icon: Icon, title, text }: { icon: typeof Database; title: string; text: string }) {
  return <Card className="p-5"><span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-50 text-blue-600"><Icon className="h-5 w-5" /></span><h2 className="mt-4 font-semibold text-slate-950">{title}</h2><p className="mt-2 text-sm leading-6 text-slate-600">{text}</p></Card>
}
