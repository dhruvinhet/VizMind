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
  return useQuery({ queryKey: workflowKeys.health, queryFn: getHealth, refetchInterval: 60_000 })
}

export function useUploadDataset() {
  const setUpload = useWorkflowStore((state) => state.setUpload)
  const notify = useUiStore((state) => state.notify)
  return useMutation({
    mutationFn: uploadDataset,
    onSuccess: (upload) => {
      setUpload(upload)
      notify('Dataset ready', 'success', `${upload.filename} is available for analysis.`)
    },
  })
}

export function useExecuteWorkflow() {
  const client = useQueryClient()
  const renderer = useSettingsStore((state) => state.renderer)
  const recordWorkflow = useWorkflowStore((state) => state.recordWorkflow)
  const notify = useUiStore((state) => state.notify)
  return useMutation({
    mutationFn: ({ uploadId, query }: { uploadId: string; query: string }) => executeWorkflow({ uploadId, query, renderer }),
    onSuccess: ({ workflow }) => {
      client.setQueryData(workflowKeys.detail(workflow.workflow_id), { workflow })
      recordWorkflow(workflow)
      notify('Workflow complete', 'success', `${workflow.visualization_plan?.recommended_chart ?? 'Visualization'} is ready.`)
    },
  })
}

export function useWorkflowQuery(workflowId: string) {
  return useQuery({ queryKey: workflowKeys.detail(workflowId), queryFn: () => getWorkflow(workflowId), enabled: Boolean(workflowId) })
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
