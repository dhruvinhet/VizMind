import axios, { AxiosError } from 'axios'

import type { ApiEnvelope, ApiFailure } from '../types/api'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v2',
  timeout: 60_000,
  headers: { Accept: 'application/json' },
})

export function unwrapEnvelope<T>(envelope: ApiEnvelope<T>): T {
  if (envelope.status === 'success' && envelope.data !== null) return envelope.data
  const error = envelope.errors[0]
  throw <ApiFailure>{
    status: null,
    code: error?.code ?? 'empty_response',
    message: error?.message ?? 'The API returned no data.',
    field: error?.field,
    requestId: envelope.metadata.request_id,
  }
}

export function normalizeApiError(error: unknown): ApiFailure {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiEnvelope<unknown>>
    const apiError = axiosError.response?.data?.errors?.[0]
    return {
      status: axiosError.response?.status ?? null,
      code: apiError?.code ?? (axiosError.code === 'ECONNABORTED' ? 'timeout' : 'connection_error'),
      message: apiError?.message ?? (axiosError.response ? 'The request could not be completed.' : 'Unable to reach the VizMind API.'),
      field: apiError?.field,
      requestId: axiosError.response?.data?.metadata?.request_id,
    }
  }
  if (isApiFailure(error)) return error
  return { status: null, code: 'unexpected_error', message: 'Something unexpected happened.' }
}

function isApiFailure(value: unknown): value is ApiFailure {
  return typeof value === 'object' && value !== null && 'code' in value && 'message' in value
}
