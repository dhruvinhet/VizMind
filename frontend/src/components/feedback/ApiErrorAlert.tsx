import { Copy, Eye, RefreshCw } from 'lucide-react'
import type { ApiFailure } from '../../types/api'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'

function guidance(error: ApiFailure): string {
  if (error.category === 'offline') return 'Check your connection and API status, then retry.'
  if (error.category === 'timeout') return 'The server may still be processing. Check workflow history before rerunning.'
  if (error.status === 413) return 'Choose a file smaller than 25 MB.'
  if (error.status === 415) return 'Verify the file extension and content signature.'
  if (error.code === 'validation_blocked') return 'The proposed chart conflicts with the dataset schema. Open workflow details to review the failed rule and suggested correction.'
  if (error.code === 'rendering_stage_failed') return 'Open workflow details to inspect the retained plan and validation artifacts.'
  if (error.status === 422) return 'Review the highlighted input or dataset fields.'
  if (error.status === 404) return 'The upload or workflow may have expired. Re-upload the dataset or choose another saved workflow.'
  if (error.category === 'provider') return 'The semantic provider is unavailable. Retry after readiness recovers.'
  return error.retryable ? 'Retry the request. If it fails again, copy the diagnostic IDs.' : 'Review the request and diagnostic IDs.'
}

export function ApiErrorAlert({ error, onRetry, onViewWorkflow }: { error: ApiFailure; onRetry?: () => void; onViewWorkflow?: () => void }) {
  const diagnostics = [error.code, error.requestId && `request ${error.requestId}`, error.workflowId && `workflow ${error.workflowId}`].filter(Boolean).join(' · ')
  const copy = () => void navigator.clipboard?.writeText(`${error.message}\n${diagnostics}`)
  return (
    <Alert title={error.category === 'cancelled' ? 'Request cancelled' : 'Request could not complete'} tone={error.category === 'cancelled' ? 'warning' : 'danger'}>
      <p>{error.message}</p>
      <p className="mt-1">{guidance(error)}</p>
      {diagnostics && <code className="mt-2 block break-all rounded bg-white/60 px-2 py-1 text-xs">{diagnostics}</code>}
      <div className="mt-3 flex flex-wrap gap-2">
        {onRetry && error.retryable && <Button size="sm" onClick={onRetry}><RefreshCw className="h-3.5 w-3.5" />Retry</Button>}
        {onViewWorkflow && <Button size="sm" variant="secondary" onClick={onViewWorkflow}><Eye className="h-3.5 w-3.5" />View workflow details</Button>}
        {diagnostics && <Button size="sm" variant="secondary" onClick={copy}><Copy className="h-3.5 w-3.5" />Copy diagnostics</Button>}
      </div>
    </Alert>
  )
}
