export type ApiStatus = 'success' | 'error'

export interface ApiError {
  code: string
  message: string
  field: string | null
}

export interface ResponseMetadata {
  request_id: string
  framework_version: string
  workflow_id: string | null
}

export interface ApiEnvelope<T> {
  status: ApiStatus
  data: T | null
  errors: ApiError[]
  metadata: ResponseMetadata
}

export interface ApiFailure {
  status: number | null
  code: string
  message: string
  field?: string | null
  requestId?: string
  workflowId?: string
  retryable: boolean
  category: 'cancelled' | 'offline' | 'timeout' | 'validation' | 'provider' | 'server' | 'unknown'
}
