import { Braces, Copy, Download, Expand, Eye, FileDown, ImageDown, LoaderCircle, Minus, Plus } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Result, VisualizationSpec } from 'vega-embed'
import type { DatasetPayload, RendererOutputPayload, ValidationReportPayload, VisualizationRecommendationPayload } from '../../types/workflow'
import { prepareVisualizationData } from '../../utils/visualizationData'
import { Alert } from '../../components/ui/Alert'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { JsonViewer } from '../../components/ui/JsonViewer'
import { Panel } from '../../components/ui/Panel'

function downloadUrl(url: string, filename: string) {
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function chartSummary(output: RendererOutputPayload, dataset: DatasetPayload, marks: number, sampled: boolean): string {
  const encoding = output.specification.encoding
  const fields = typeof encoding === 'object' && encoding ? Object.values(encoding).flatMap((entry) => typeof entry === 'object' && entry && 'field' in entry ? [String((entry as { field: unknown }).field)] : []) : []
  return `${String(output.specification.title ?? 'Visualization')}. ${String(output.specification.mark && typeof output.specification.mark === 'object' && 'type' in output.specification.mark ? output.specification.mark.type : 'Chart')} using ${fields.join(', ') || 'dataset fields'}. Based on ${dataset.row_count.toLocaleString()} source rows and ${marks.toLocaleString()} rendered records${sampled ? ' using an evenly spaced browser sample' : ''}.`
}

export function VisualizationViewer({ output, dataset, validation, recommendations = [] }: { output: RendererOutputPayload; dataset: DatasetPayload; validation: ValidationReportPayload; recommendations?: VisualizationRecommendationPayload[] }) {
  const host = useRef<HTMLDivElement>(null)
  const frame = useRef<HTMLElement>(null)
  const view = useRef<Result | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [showSpec, setShowSpec] = useState(false)
  const [showLegend, setShowLegend] = useState(true)
  const [zoom, setZoom] = useState(100)
  const primaryId = recommendations[0]?.visualization_id ?? 'selected'
  const [selectedId, setSelectedId] = useState(primaryId)
  useEffect(() => setSelectedId(primaryId), [output, primaryId])
  const alternative = output.alternatives?.find((item) => item.visualization_id === selectedId)
  const activeOutput = useMemo<RendererOutputPayload>(() => ({ ...output, specification: alternative?.specification ?? output.specification }), [alternative?.specification, output])
  const activeRecommendation = recommendations.find((item) => item.visualization_id === selectedId)
  const prepared = useMemo(() => prepareVisualizationData(activeOutput.specification, dataset), [activeOutput.specification, dataset])
  const summary = chartSummary(activeOutput, dataset, prepared.outputRows, prepared.sampled)

  useEffect(() => {
    if (!host.current || !validation.is_valid) return
    let active = true
    setError(null)
    setLoading(true)
    const specification: Record<string, unknown> = { ...prepared.specification, data: { values: prepared.values } }
    delete specification.$schema
    if (!showLegend && isRecord(specification.encoding) && isRecord(specification.encoding.color)) specification.encoding = { ...specification.encoding, color: { ...specification.encoding.color, legend: null } }
    specification.width = 'container'
    void import('vega-embed').then(({ default: embed }) => embed(host.current as HTMLElement, specification as VisualizationSpec, { actions: false, renderer: prepared.outputRows > 1_000 ? 'canvas' : 'svg', tooltip: true })).then((result) => {
      if (!active) result.view.finalize()
      else view.current = result
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : 'The renderer could not display this specification.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; view.current?.view.finalize(); view.current = null }
  }, [prepared, showLegend, validation.is_valid])

  if (!validation.is_valid) return <Alert title="Visualization blocked" tone="danger">The validation report contains errors. VizMind will not display an invalid chart.</Alert>
  if (prepared.sourceRows === 0) return <Alert title="No matching data" tone="warning">No records remain after applying the workflow filters.</Alert>

  const exportImage = async (type: 'png' | 'svg') => {
    if (!view.current) return
    downloadUrl(await view.current.view.toImageURL(type), `vizmind-chart.${type}`)
  }
  const downloadSpec = () => {
    const blob = new Blob([JSON.stringify(activeOutput.specification, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    downloadUrl(url, 'vizmind-vega-lite.json')
    URL.revokeObjectURL(url)
  }
  const exportPdf = () => {
    const popup = window.open('', '_blank')
    if (!popup) return
    popup.opener = null
    popup.document.title = 'VizMind visualization'
    const main = popup.document.createElement('main')
    const heading = popup.document.createElement('h1')
    const caption = popup.document.createElement('p')
    heading.textContent = String(activeOutput.specification.title ?? 'Visualization')
    caption.textContent = summary
    main.appendChild(heading)
    const image = host.current?.querySelector('svg')
    if (image) main.appendChild(popup.document.importNode(image, true))
    main.appendChild(caption)
    popup.document.body.replaceChildren(main)
    popup.focus()
    popup.print()
  }

  return <Panel title="Visualization" description="Validated, renderer-ready output" action={<Badge tone="success">{Math.round(validation.overall_score * (validation.overall_score <= 1 ? 100 : 1))}% valid</Badge>}>
    {(recommendations.length > 1 || (output.alternatives?.length ?? 0) > 0) && <section className="mb-4" aria-label="Visualization recommendations"><p className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">Recommended views</p><div className="flex flex-wrap gap-2">{recommendations.map((item, index) => { const available = index === 0 || output.alternatives?.some((candidate) => candidate.visualization_id === item.visualization_id); return <Button aria-pressed={selectedId === item.visualization_id} disabled={!available} key={item.visualization_id} onClick={() => setSelectedId(item.visualization_id)} size="sm" variant={selectedId === item.visualization_id ? 'primary' : 'secondary'}>{item.display_name} <span className="opacity-70">{Math.round(item.confidence * 100)}%</span></Button> })}</div>{activeRecommendation && <div className="mt-2 rounded-lg bg-violet-50 p-3 text-xs leading-5 text-violet-950 dark:bg-violet-950/30 dark:text-violet-100"><strong>Why this view:</strong> {activeRecommendation.reason}{activeRecommendation.assumptions.length > 0 && <span className="mt-1 block"><strong>Assumptions:</strong> {activeRecommendation.assumptions.join('; ')}</span>}<Button className="mt-2" onClick={() => void navigator.clipboard?.writeText(activeRecommendation.reason)} size="sm" variant="ghost"><Copy className="h-3.5 w-3.5" />Copy reasoning</Button></div>}</section>}
    <div className="mb-3 flex flex-wrap items-center gap-2" role="toolbar" aria-label="Chart actions"><Button aria-pressed={showLegend} onClick={() => setShowLegend((value) => !value)} size="sm" variant="secondary"><Eye className="h-3.5 w-3.5" />Legend</Button><Button aria-label="Zoom out" disabled={zoom <= 80} onClick={() => setZoom((value) => value - 10)} size="sm" variant="ghost"><Minus className="h-4 w-4" /></Button><span className="text-xs text-slate-500">{zoom}%</span><Button aria-label="Zoom in" disabled={zoom >= 140} onClick={() => setZoom((value) => value + 10)} size="sm" variant="ghost"><Plus className="h-4 w-4" /></Button><Button onClick={() => void frame.current?.requestFullscreen()} size="sm" variant="secondary"><Expand className="h-3.5 w-3.5" />Fullscreen</Button><Button onClick={() => void exportImage('png')} size="sm" variant="secondary"><ImageDown className="h-3.5 w-3.5" />PNG</Button><Button onClick={() => void exportImage('svg')} size="sm" variant="secondary"><Download className="h-3.5 w-3.5" />SVG</Button><Button onClick={exportPdf} size="sm" variant="secondary"><FileDown className="h-3.5 w-3.5" />PDF</Button><Button onClick={downloadSpec} size="sm" variant="secondary"><Braces className="h-3.5 w-3.5" />Spec</Button><Button onClick={() => void navigator.clipboard?.writeText(summary)} size="sm" variant="ghost"><Copy className="h-3.5 w-3.5" />Copy summary</Button></div>
    <figure ref={frame} className="rounded-xl bg-white p-2 dark:bg-slate-950" aria-label={summary}><div className="relative min-h-80 overflow-auto"><div style={{ transform: `scale(${zoom / 100})`, transformOrigin: 'top left', width: `${10000 / zoom}%` }}><div ref={host} /></div>{loading && <div className="absolute inset-0 grid place-items-center bg-white/85" role="status"><span className="flex items-center gap-2 text-sm font-semibold text-slate-600"><LoaderCircle className="h-5 w-5 animate-spin text-violet-600" />Rendering validated chart</span></div>}</div><figcaption className="mt-3 rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600 dark:bg-slate-900 dark:text-slate-300">{summary}</figcaption></figure>
    {prepared.sampled && <div className="mt-3"><Alert title="Browser rendering sample" tone="warning">This unaggregated chart uses {prepared.outputRows.toLocaleString()} evenly spaced records from {prepared.sourceRows.toLocaleString()} matching rows. Backend aggregation is required for a lossless large-data view.</Alert></div>}
    {error && <div className="mt-3"><Alert title="Renderer failure" tone="danger">{error}<div className="mt-2"><Button onClick={() => setShowLegend((value) => !value)} size="sm">Retry renderer</Button></div></Alert></div>}
    <details className="mt-4" open={showSpec}><summary className="cursor-pointer text-xs font-bold uppercase tracking-wide text-slate-500" onClick={(event) => { event.preventDefault(); setShowSpec((value) => !value) }}>{showSpec ? 'Hide renderer specification' : 'View renderer specification'}</summary>{showSpec && <div className="mt-3"><JsonViewer value={activeOutput.specification} /></div>}</details>
  </Panel>
}
