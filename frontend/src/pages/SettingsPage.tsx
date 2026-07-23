import { Check, Settings2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Alert } from '../components/ui/Alert'
import { Panel } from '../components/ui/Panel'
import { PageHeader } from '../components/ui/PageHeader'
import { useSettingsStore } from '../stores/settingsStore'

export function SettingsPage() {
  const settings = useSettingsStore()
  const [baseUrl, setBaseUrl] = useState(settings.apiBaseUrl)
  const [saved, setSaved] = useState(false)
  const submit = (event: FormEvent) => { event.preventDefault(); settings.setApiBaseUrl(baseUrl.trim() || '/api/v2'); setSaved(true) }
  return <div className="mx-auto max-w-3xl"><PageHeader eyebrow="Preferences" title="Settings" description="Configure transport and presentation choices for this browser session." />{saved && <div className="mb-5"><Alert title="Settings saved" tone="success">New requests will use the updated API base URL.</Alert></div>}<Panel title="API connection" description="The versioned Sprint 9 REST endpoint"><form className="space-y-5" onSubmit={submit}><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800">Base URL</span><input value={baseUrl} onChange={(event) => { setBaseUrl(event.target.value); setSaved(false) }} className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" /></label><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800">Renderer</span><select value={settings.renderer} onChange={(event) => settings.setRenderer(event.target.value as 'vega_lite')} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm"><option value="vega_lite">Vega-Lite</option></select></label><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800">Interface density</span><select value={settings.density} onChange={(event) => settings.setDensity(event.target.value as 'comfortable' | 'compact')} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></label><button className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"><Check className="h-4 w-4" />Save settings</button></form></Panel><div className="mt-5 flex items-start gap-3 rounded-xl bg-slate-100 p-4 text-sm text-slate-600"><Settings2 className="mt-0.5 h-4 w-4" /><p>Settings are session-local and do not change backend behavior or framework configuration.</p></div></div>
}
