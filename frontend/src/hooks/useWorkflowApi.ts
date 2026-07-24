import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  executeWorkflow,
  getExplanation,
  getHealth,
  getRender,
  getValidation,
  getWorkflow,
  uploadDataset,
} from '../services/workflow'
import { normalizeApiError } from '../services/api'
import { useSettingsStore } from '../stores/settingsStore'
import { useUiStore } from '../stores/uiStore'
import { useWorkflowStore } from '../stores/workflowStore'

export const workflowKeys = {
  health: ['health'] as const,
  detail: (id: string) => ['workflow', id] as const,
  explanation: (id: string) => ['workflow', id, 'explanation'] as const,
  validation: (id: string) => ['workflow', id, 'validation'] as const,
  render: (id: string) => ['workflow', id, 'render'] as const,
}

export function useHealthQuery() {
  return useQuery({
    queryKey: workflowKeys.health,
    queryFn: getHealth,
    refetchInterval: 30_000,
    retry: false,
    refetchOnReconnect: true,
  })
}

export interface UploadMutationInput {
  file: File
  signal?: AbortSignal
  onProgress?: (percent: number) => void
}

export function useUploadDataset() {
  const setUpload = useWorkflowStore((state) => state.setUpload)
  const notify = useUiStore((state) => state.notify)
  return useMutation({
    mutationFn: ({ file, signal, onProgress }: UploadMutationInput) => uploadDataset(file, { signal, onProgress }),
    onSuccess: (upload) => {
      setUpload(upload)
      notify('Dataset ready', 'success', `${upload.filename} is available for analysis.`)
    },
    onError: (reason) => {
      const error = normalizeApiError(reason)
      if (error.category !== 'cancelled') notify('Upload failed', 'error', error.message, error.requestId)
    },
  })
}

export function useExecuteWorkflow() {
  const client = useQueryClient()
  const renderer = useSettingsStore((state) => state.renderer)
  const recordWorkflow = useWorkflowStore((state) => state.recordWorkflow)
  const notify = useUiStore((state) => state.notify)
  return useMutation({
    mutationFn: ({ uploadId, query, sheetName, signal }: { uploadId: string; query: string; sheetName?: string | null; signal?: AbortSignal }) => executeWorkflow({ uploadId, query, sheetName, signal, renderer }),
    onSuccess: ({ workflow }, variables) => {
      client.setQueryData(workflowKeys.detail(workflow.workflow_id), { workflow })
      recordWorkflow(workflow, variables.uploadId)
      notify('Workflow complete', 'success', `${workflow.visualization_plan?.visualization_id ?? workflow.visualization_plan?.recommended_chart ?? 'Visualization'} is ready.`)
    },
    onError: (reason) => {
      const error = normalizeApiError(reason)
      if (error.category !== 'cancelled') notify('Workflow failed', 'error', error.message, [error.requestId, error.workflowId].filter(Boolean).join(' · '))
    },
  })
}

export function useWorkflowQuery(workflowId: string) {
  return useQuery({
    queryKey: workflowKeys.detail(workflowId),
    queryFn: () => getWorkflow(workflowId),
    enabled: Boolean(workflowId),
    staleTime: 5 * 60_000,
    retry: 2,
    refetchOnReconnect: true,
  })
}

export function useExplanationQuery(workflowId: string, enabled = true) {
  return useQuery({ queryKey: workflowKeys.explanation(workflowId), queryFn: () => getExplanation(workflowId), enabled: enabled && Boolean(workflowId) })
}

export function useValidationQuery(workflowId: string, enabled = true) {
  return useQuery({ queryKey: workflowKeys.validation(workflowId), queryFn: () => getValidation(workflowId), enabled: enabled && Boolean(workflowId) })
}

export function useRenderQuery(workflowId: string, enabled = true) {
  return useQuery({ queryKey: workflowKeys.render(workflowId), queryFn: () => getRender(workflowId), enabled: enabled && Boolean(workflowId) })
}
