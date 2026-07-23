import { beforeEach, describe, expect, it } from 'vitest'
import { useUiStore } from './uiStore'
import { useWorkflowStore } from './workflowStore'
import type { WorkflowPayload } from '../types/workflow'

describe('Zustand session stores', () => {
  beforeEach(() => {
    useUiStore.setState({ sidebarOpen: false, loadingMessage: null, notifications: [] })
    useWorkflowStore.setState({ upload: null, activeWorkflowId: null, history: [] })
  })

  it('tracks and dismisses notifications', () => {
    useUiStore.getState().notify('Ready', 'success')
    const id = useUiStore.getState().notifications[0].id
    useUiStore.getState().dismissNotification(id)
    expect(useUiStore.getState().notifications).toHaveLength(0)
  })

  it('records workflow history without duplicating an id', () => {
    const workflow = { workflow_id: 'wf-1', user_query: 'Show sales', status: 'completed', visualization_plan: { recommended_chart: 'bar' }, execution_metadata: { started_at: '2026-01-01T00:00:00Z' } } as WorkflowPayload
    useWorkflowStore.getState().recordWorkflow(workflow)
    useWorkflowStore.getState().recordWorkflow(workflow)
    expect(useWorkflowStore.getState().history).toHaveLength(1)
    expect(useWorkflowStore.getState().activeWorkflowId).toBe('wf-1')
  })
})
