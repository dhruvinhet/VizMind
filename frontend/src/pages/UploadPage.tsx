import { LockKeyhole } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { UploadDropzone } from '../features/upload/UploadDropzone'

export function UploadPage() {
  return <div className="mx-auto max-w-4xl"><PageHeader eyebrow="Step 1" title="Bring your dataset" description="Choose a supported file and VizMind will send it to the workflow API for temporary processing." /><Card className="p-5 sm:p-7"><UploadDropzone /><div className="mt-5 flex items-start gap-3 rounded-xl bg-slate-50 p-4 text-sm text-slate-600"><LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" /><p>Uploads are used only for the current workflow. Authentication and persistent storage are intentionally outside this release.</p></div></Card></div>
}
