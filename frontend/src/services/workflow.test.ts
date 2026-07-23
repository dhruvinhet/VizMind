import type { AxiosAdapter } from 'axios'
import { afterEach, describe, expect, it } from 'vitest'
import { apiClient } from './api'
import { executeWorkflow, getHealth, uploadDataset } from './workflow'

const originalAdapter = apiClient.defaults.adapter
afterEach(() => { apiClient.defaults.adapter = originalAdapter })

function transport(data: unknown): AxiosAdapter {
  return async (config) => ({ data, status: 200, statusText: 'OK', headers: {}, config })
}

describe('workflow API service', () => {
  it('unwraps the common response envelope', async () => {
    apiClient.defaults.adapter = transport({ status: 'success', data: { status: 'healthy', framework_version: '1.0.0', available_renderers: ['vega_lite'], registered_workflow_stages: ['load'] }, errors: [], metadata: { request_id: 'req-1', framework_version: '1.0.0', workflow_id: null } })
    await expect(getHealth()).resolves.toMatchObject({ status: 'healthy', framework_version: '1.0.0' })
  })

  it('sends uploads as multipart form data', async () => {
    let requestBody: unknown
    apiClient.defaults.adapter = async (config) => { requestBody = config.data; return transport({ status: 'success', data: { upload_id: 'up-1', filename: 'sales.csv', format: 'csv', size_bytes: 8, checksum: 'abc' }, errors: [], metadata: { request_id: 'req-2', framework_version: '1.0.0', workflow_id: null } })(config) }
    const result = await uploadDataset(new File(['a,b\n1,2'], 'sales.csv', { type: 'text/csv' }))
    expect(result.upload_id).toBe('up-1')
    expect(requestBody).toBeInstanceOf(FormData)
  })

  it('maps workflow input to the Sprint 9 transport contract', async () => {
    let body = ''
    apiClient.defaults.adapter = async (config) => { body = String(config.data); return transport({ status: 'success', data: { workflow: { workflow_id: 'wf-1' } }, errors: [], metadata: { request_id: 'req-3', framework_version: '1.0.0', workflow_id: 'wf-1' } })(config) }
    const result = await executeWorkflow({ uploadId: 'up_123456789012345678901234', query: 'Show sales' })
    expect(JSON.parse(body)).toMatchObject({ upload_id: 'up_123456789012345678901234', user_query: 'Show sales', renderer: { renderer: 'vega_lite' } })
    expect(result.workflow.workflow_id).toBe('wf-1')
  })
})
