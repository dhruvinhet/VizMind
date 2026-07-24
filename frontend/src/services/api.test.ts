import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'
import type { ApiEnvelope } from '../types/api'
import { normalizeApiError } from './api'

describe('API failure normalization', () => {
  it('preserves request and workflow identifiers with recovery category', () => {
    const data: ApiEnvelope<unknown> = { status: 'error', data: null, errors: [{ code: 'provider_unavailable', message: 'Provider unavailable', field: null }], metadata: { request_id: 'req-1', workflow_id: 'wf-1', framework_version: '1.0.0' } }
    const response = { data, status: 503, statusText: 'Unavailable', headers: {}, config: {} as InternalAxiosRequestConfig } as AxiosResponse<ApiEnvelope<unknown>>
    const result = normalizeApiError(new AxiosError('failed', 'ERR_BAD_RESPONSE', response.config, undefined, response))
    expect(result).toMatchObject({ requestId: 'req-1', workflowId: 'wf-1', category: 'provider', retryable: true })
  })
})
