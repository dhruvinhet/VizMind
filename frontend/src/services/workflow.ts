import type { ApiEnvelope } from '../types/api'
import type {
  ArtifactData,
  ExplanationPayload,
  HealthData,
  RendererOutputPayload,
  UploadData,
  ValidationReportPayload,
  VersionData,
  WorkflowData,
} from '../types/workflow'
import { apiClient, unwrapEnvelope } from './api'

export async function getHealth(): Promise<HealthData> {
  const { data } = await apiClient.get<ApiEnvelope<HealthData>>('/health')
  return unwrapEnvelope(data)
}

export async function getVersion(): Promise<VersionData> {
  const { data } = await apiClient.get<ApiEnvelope<VersionData>>('/version')
  return unwrapEnvelope(data)
}

export interface UploadOptions {
  signal?: AbortSignal
  onProgress?: (percent: number) => void
}

export async function uploadDataset(file: File, options: UploadOptions = {}): Promise<UploadData> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await apiClient.post<ApiEnvelope<UploadData>>('/upload', form, {
    signal: options.signal,
    onUploadProgress: (event) => {
      if (event.total && options.onProgress) {
        options.onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)))
      }
    },
  })
  return unwrapEnvelope(data)
}

export interface ExecuteWorkflowInput {
  uploadId: string
  query: string
  renderer?: 'vega_lite'
  encoding?: string
  sheetName?: string | null
  signal?: AbortSignal
}

export async function executeWorkflow(input: ExecuteWorkflowInput): Promise<WorkflowData> {
  const { data } = await apiClient.post<ApiEnvelope<WorkflowData>>(
    '/workflow',
    {
      upload_id: input.uploadId,
      user_query: input.query,
      renderer: { renderer: input.renderer ?? 'vega_lite' },
      encoding: input.encoding ?? 'utf-8',
      sheet_name: input.sheetName ?? null,
    },
    { signal: input.signal },
  )
  return unwrapEnvelope(data)
}

export async function executeQuery(input: ExecuteWorkflowInput): Promise<WorkflowData> {
  const { data } = await apiClient.post<ApiEnvelope<WorkflowData>>(
    '/query',
    {
      upload_id: input.uploadId,
      query: input.query,
      renderer: { renderer: input.renderer ?? 'vega_lite' },
      encoding: input.encoding ?? 'utf-8',
      sheet_name: input.sheetName ?? null,
    },
    { signal: input.signal },
  )
  return unwrapEnvelope(data)
}

export async function getWorkflow(workflowId: string): Promise<WorkflowData> {
  const { data } = await apiClient.get<ApiEnvelope<WorkflowData>>(`/workflow/${workflowId}`)
  return unwrapEnvelope(data)
}

export async function getExplanation(workflowId: string): Promise<ArtifactData<ExplanationPayload>> {
  const { data } = await apiClient.get<ApiEnvelope<ArtifactData<ExplanationPayload>>>(`/explanation/${workflowId}`)
  return unwrapEnvelope(data)
}

export async function getValidation(workflowId: string): Promise<ArtifactData<ValidationReportPayload>> {
  const { data } = await apiClient.get<ApiEnvelope<ArtifactData<ValidationReportPayload>>>(`/validation/${workflowId}`)
  return unwrapEnvelope(data)
}

export async function getRender(workflowId: string): Promise<ArtifactData<RendererOutputPayload>> {
  const { data } = await apiClient.get<ApiEnvelope<ArtifactData<RendererOutputPayload>>>(`/render/${workflowId}`)
  return unwrapEnvelope(data)
}
