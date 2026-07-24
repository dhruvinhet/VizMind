import { create } from 'zustand'
import { persist } from 'zustand/middleware'

import type { DatasetPreview, UploadData, WorkflowPayload } from '../types/workflow'
import type { WorkflowHistoryItem } from '../types/ui'

interface WorkflowState {
  sessionId: string
  upload: UploadData | null
  uploads: UploadData[]
  previews: Record<string, DatasetPreview>
  activeWorkflowId: string | null
  history: WorkflowHistoryItem[]
  setUpload: (upload: UploadData | null) => void
  setPreview: (uploadId: string, preview: DatasetPreview) => void
  removeUpload: (uploadId: string) => void
  recordWorkflow: (workflow: WorkflowPayload, uploadId?: string) => void
  selectWorkflow: (workflowId: string | null) => void
  clearSession: () => void
}

function createSessionId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `session-${Date.now().toString(36)}`
}

export const useWorkflowStore = create<WorkflowState>()(persist((set) => ({
  sessionId: createSessionId(),
  upload: null,
  uploads: [],
  previews: {},
  activeWorkflowId: null,
  history: [],
  setUpload: (upload) => set((state) => ({
    upload,
    uploads: upload
      ? [upload, ...state.uploads.filter((item) => item.upload_id !== upload.upload_id)].slice(0, 10)
      : state.uploads,
  })),
  setPreview: (uploadId, preview) => set((state) => ({ previews: { ...state.previews, [uploadId]: preview } })),
  removeUpload: (uploadId) => set((state) => {
    const uploads = state.uploads.filter((item) => item.upload_id !== uploadId)
    const previews = { ...state.previews }
    delete previews[uploadId]
    return {
      uploads,
      previews,
      upload: state.upload?.upload_id === uploadId ? uploads[0] ?? null : state.upload,
    }
  }),
  selectWorkflow: (activeWorkflowId) => set({ activeWorkflowId }),
  recordWorkflow: (workflow, uploadId) => set((state) => {
    const item: WorkflowHistoryItem = {
      workflowId: workflow.workflow_id,
      query: workflow.user_query,
      chartType: workflow.visualization_plan?.visualization_id ?? workflow.visualization_plan?.recommended_chart ?? 'unavailable',
      status: workflow.status,
      createdAt: workflow.execution_metadata.started_at ?? new Date().toISOString(),
      uploadId: uploadId ?? state.upload?.upload_id,
    }
    return {
      activeWorkflowId: workflow.workflow_id,
      history: [item, ...state.history.filter((entry) => entry.workflowId !== workflow.workflow_id)].slice(0, 20),
    }
  }),
  clearSession: () => set({
    sessionId: createSessionId(),
    upload: null,
    uploads: [],
    previews: {},
    activeWorkflowId: null,
    history: [],
  }),
}), {
  name: 'vizmind-workflow-session',
  version: 2,
  partialize: (state) => ({
    sessionId: state.sessionId,
    upload: state.upload,
    uploads: state.uploads,
    previews: state.previews,
    activeWorkflowId: state.activeWorkflowId,
    history: state.history,
  }),
}))
