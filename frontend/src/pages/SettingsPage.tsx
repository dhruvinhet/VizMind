import { Check, LoaderCircle, PlugZap, Settings2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import type { ApiEnvelope } from '../types/api'
import type { HealthData } from '../types/workflow'
import { apiClient, unwrapEnvelope } from '../services/api'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Panel } from '../components/ui/Panel'
import { PageHeader } from '../components/ui/PageHeader'
import { isValidApiBaseUrl, useSettingsStore } from '../stores/settingsStore'

export function SettingsPage() {
  const settings = useSettingsStore()
  const [baseUrl, setBaseUrl] = useState(settings.apiBaseUrl)
  const [saved, setSaved] = useState(false)
  const [testing, setTesting] = useState(false)
  const [connection, setConnection] = useState<'success' | 'failure' | null>(null)
  const normalized = baseUrl.trim() || '/api/v2'
  const urlError = isValidApiBaseUrl(normalized) ? null : 'Use an absolute HTTP(S) URL or a same-origin path beginning with /api/.'
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (urlError) return
    settings.setApiBaseUrl(normalized)
    setSaved(true)
  }
  const testConnection = async () => {
    if (urlError) return
    setTesting(true)
    setConnection(null)
    try {
      const response = await apiClient.get<ApiEnvelope<HealthData>>('/health', { baseURL: normalized, timeout: 5_000 })
      const health = unwrapEnvelope(response.data)
      setConnection(health.status === 'healthy' ? 'success' : 'failure')
    } catch {
      setConnection('failure')
    } finally {
      setTesting(false)
    }
  }
  return <div className="mx-auto max-w-3xl"><PageHeader eyebrow="Browser preferences" title="Settings" description="Connection and presentation settings are versioned and persisted in this browser." />{saved && <div className="mb-5"><Alert title="Settings saved" tone="success">New requests will use the updated API base URL.</Alert></div>}{connection && <div className="mb-5"><Alert title={connection === 'success' ? 'API is ready' : 'API is unavailable or degraded'} tone={connection === 'success' ? 'success' : 'warning'}>{connection === 'success' ? 'The readiness endpoint responded successfully.' : 'Check the URL, network, provider readiness, and CORS configuration.'}</Alert></div>}<Panel title="Studio preferences" description="Safe transport and presentation controls"><form className="space-y-5" onSubmit={submit}><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800 dark:text-slate-200">API base URL</span><input aria-invalid={Boolean(urlError)} value={baseUrl} onChange={(event) => { setBaseUrl(event.target.value); setSaved(false); setConnection(null) }} className={`w-full rounded-xl border px-4 py-3 text-sm outline-none focus:ring-4 dark:bg-slate-950 ${urlError ? 'border-rose-400 focus:ring-rose-100' : 'border-slate-300 focus:border-violet-500 focus:ring-violet-100 dark:border-slate-700'}`} />{urlError && <p className="mt-1 text-xs text-rose-700">{urlError}</p>}</label><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800 dark:text-slate-200">Renderer</span><select value={settings.renderer} onChange={(event) => settings.setRenderer(event.target.value as 'vega_lite')} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm dark:border-slate-700 dark:bg-slate-950"><option value="vega_lite">Vega-Lite</option></select></label><div className="grid gap-4 sm:grid-cols-2"><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800 dark:text-slate-200">Interface density</span><select value={settings.density} onChange={(event) => settings.setDensity(event.target.value as 'comfortable' | 'compact')} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm dark:border-slate-700 dark:bg-slate-950"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></label><label className="block"><span className="mb-2 block text-sm font-semibold text-slate-800 dark:text-slate-200">Theme</span><select value={settings.theme} onChange={(event) => settings.setTheme(event.target.value as 'light' | 'dark' | 'system')} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm dark:border-slate-700 dark:bg-slate-950"><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></label></div><div className="flex flex-wrap gap-3"><Button disabled={Boolean(urlError)} type="submit"><Check className="h-4 w-4" />Save settings</Button><Button disabled={Boolean(urlError) || testing} onClick={() => void testConnection()} variant="secondary">{testing ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <PlugZap className="h-4 w-4" />}Test connection</Button></div></form></Panel><div className="mt-5 flex items-start gap-3 rounded-xl bg-slate-100 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300"><Settings2 className="mt-0.5 h-4 w-4" /><p>Only public resource identifiers and bounded previews are persisted. API credentials are never stored by VizMind Studio.</p></div></div>
}
