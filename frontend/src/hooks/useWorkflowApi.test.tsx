import { QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createQueryClient } from '../app/queryClient'
import { useHealthQuery } from './useWorkflowApi'

const getHealth = vi.fn()
vi.mock('../services/workflow', () => ({
  getHealth: (...args: unknown[]) => getHealth(...args), executeWorkflow: vi.fn(), getExplanation: vi.fn(), getRender: vi.fn(), getValidation: vi.fn(), getWorkflow: vi.fn(), uploadDataset: vi.fn(),
}))

describe('useHealthQuery', () => {
  beforeEach(() => getHealth.mockReset())
  it('loads health through TanStack Query', async () => {
    getHealth.mockResolvedValue({ status: 'healthy', framework_version: '1.0.0', available_renderers: ['vega_lite'], registered_workflow_stages: [] })
    const client = createQueryClient()
    const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>
    const { result } = renderHook(() => useHealthQuery(), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(result.current.data?.status).toBe('healthy')
    expect(getHealth).toHaveBeenCalledTimes(1)
  })
})
