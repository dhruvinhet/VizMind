import { create } from 'zustand'

import type { UploadData, WorkflowPayload } from '../types/workflow'
import type { WorkflowHistoryItem } from '../types/ui'

interface WorkflowState {
  upload: UploadData | null
  activeWorkflowId: string | null
  history: WorkflowHistoryItem[]
  setUpload: (upload: UploadData | null) => void
  recordWorkflow: (workflow: WorkflowPayload) => void
  selectWorkflow: (workflowId: string | null) => void
  clearSession: () => void
}

export const useWorkflowStore = create<WorkflowState>((set) => ({
  upload: null,
  activeWorkflowId: null,
  history: [],
  setUpload: (upload) => set({ upload }),
  selectWorkflow: (activeWorkflowId) => set({ activeWorkflowId }),
  recordWorkflow: (workflow) => set((state) => {
    const item: WorkflowHistoryItem = {
      workflowId: workflow.workflow_id,
      query: workflow.user_query,
      chartType: workflow.visualization_plan?.recommended_chart ?? 'unavailable',
      status: workflow.status,
      createdAt: workflow.execution_metadata.started_at ?? new Date().toISOString(),
    }
    return {
      activeWorkflowId: workflow.workflow_id,
      history: [item, ...state.history.filter((entry) => entry.workflowId !== workflow.workflow_id)].slice(0, 20),
    }
  }),
  clearSession: () => set({ upload: null, activeWorkflowId: null, history: [] }),
}))
