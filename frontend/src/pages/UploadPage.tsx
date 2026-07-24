import { LockKeyhole } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { UploadDropzone } from '../features/upload/UploadDropzone'

export function UploadPage() {
  return <div className="mx-auto max-w-4xl"><PageHeader eyebrow="Data onboarding" title="Bring your data into focus" description="Validate one or more structured datasets, inspect a bounded preview, then choose which source to explore." /><Card className="p-5 sm:p-7"><UploadDropzone /><div className="mt-5 flex items-start gap-3 rounded-xl bg-slate-50 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300"><LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" /><p>Uploads are retained temporarily according to the API retention policy. Clearing a dataset here removes browser metadata, not the server copy. Deploy VizMind only on a trusted private network until authentication is added.</p></div></Card></div>
}
