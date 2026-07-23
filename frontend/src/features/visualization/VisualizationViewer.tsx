import { Braces, ChartNoAxesCombined } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import embed, { type Result, type VisualizationSpec } from 'vega-embed'
import type { DatasetPayload, RendererOutputPayload } from '../../types/workflow'
import { Alert } from '../../components/ui/Alert'
import { Badge } from '../../components/ui/Badge'
import { JsonViewer } from '../../components/ui/JsonViewer'
import { Panel } from '../../components/ui/Panel'

function rowsAsRecords(dataset: DatasetPayload) {
  return dataset.raw_dataframe.rows.map((row) => Object.fromEntries(dataset.raw_dataframe.columns.map((column, index) => [column, row[index]])))
}

export function VisualizationViewer({ output, dataset }: { output: RendererOutputPayload; dataset: DatasetPayload }) {
  const host = useRef<HTMLDivElement>(null)
  const [error, setError] = useState<string | null>(null)
  const [showSpec, setShowSpec] = useState(false)
  useEffect(() => {
    if (!host.current) return
    let result: Result | undefined
    let active = true
    const specification = structuredClone(output.specification) as VisualizationSpec & { data?: unknown }
    specification.data = { values: rowsAsRecords(dataset) }
    void embed(host.current, specification, { actions: false, renderer: 'svg' }).then((next) => { if (active) result = next; else next.view.finalize() }).catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'The renderer could not display this specification.') })
    return () => { active = false; result?.view.finalize() }
  }, [dataset, output])
  return <Panel title="Visualization" description="Rendered directly from the API specification" action={<div className="flex items-center gap-2"><Badge tone="info">{output.renderer}</Badge><button onClick={() => setShowSpec((value) => !value)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"><Braces className="h-4 w-4" />{showSpec ? 'Hide spec' : 'View spec'}</button></div>}>
    {error ? <Alert title="Renderer failure" tone="danger">{error}</Alert> : <div className="min-h-80 overflow-x-auto rounded-xl bg-white" ref={host} />}
    {showSpec && <div className="mt-5"><div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500"><ChartNoAxesCombined className="h-4 w-4" />Renderer output</div><JsonViewer value={output.specification} /></div>}
  </Panel>
}
