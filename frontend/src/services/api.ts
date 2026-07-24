import axios, { AxiosError } from 'axios'

import type { ApiEnvelope, ApiFailure } from '../types/api'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v2',
  timeout: 90_000,
  headers: { Accept: 'application/json' },
})

function categoryFor(status: number | null, code: string): ApiFailure['category'] {
  if (code === 'request_cancelled') return 'cancelled'
  if (code === 'offline' || code === 'connection_error') return 'offline'
  if (code === 'timeout') return 'timeout'
  if (status === 400 || status === 413 || status === 415 || status === 422) return 'validation'
  if (status === 502 || status === 503 || code.includes('provider')) return 'provider'
  if (status !== null && status >= 500) return 'server'
  return 'unknown'
}

function isRetryable(status: number | null, category: ApiFailure['category']): boolean {
  return category === 'offline' || category === 'timeout' || category === 'provider' || status === 429 || (status !== null && status >= 500)
}

export function unwrapEnvelope<T>(envelope: ApiEnvelope<T>): T {
  if (envelope.status === 'success' && envelope.data !== null) return envelope.data
  const error = envelope.errors[0]
  throw <ApiFailure>{
    status: null,
    code: error?.code ?? 'empty_response',
    message: error?.message ?? 'The API returned no data.',
    field: error?.field,
    requestId: envelope.metadata.request_id,
    workflowId: envelope.metadata.workflow_id ?? undefined,
    retryable: false,
    category: 'unknown',
  }
}

export function normalizeApiError(error: unknown): ApiFailure {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiEnvelope<unknown>>
    const apiError = axiosError.response?.data?.errors?.[0]
    const status = axiosError.response?.status ?? null
    const offline = typeof navigator !== 'undefined' && navigator.onLine === false
    const cancelled = axiosError.code === 'ERR_CANCELED'
    const code = cancelled
      ? 'request_cancelled'
      : offline
        ? 'offline'
        : apiError?.code ?? (axiosError.code === 'ECONNABORTED' ? 'timeout' : 'connection_error')
    const category = categoryFor(status, code)
    return {
      status,
      code,
      message: cancelled
        ? 'The request was cancelled.'
        : offline
          ? 'You appear to be offline. Reconnect and try again.'
          : apiError?.message ?? (axiosError.response ? 'The request could not be completed.' : 'Unable to reach the VizMind API.'),
      field: apiError?.field,
      requestId: axiosError.response?.data?.metadata?.request_id,
      workflowId: axiosError.response?.data?.metadata?.workflow_id ?? undefined,
      retryable: isRetryable(status, category),
      category,
    }
  }
  if (isApiFailure(error)) return error
  return {
    status: null,
    code: 'unexpected_error',
    message: 'Something unexpected happened.',
    retryable: false,
    category: 'unknown',
  }
}

function isApiFailure(value: unknown): value is ApiFailure {
  return typeof value === 'object' && value !== null && 'code' in value && 'message' in value && 'retryable' in value
}
