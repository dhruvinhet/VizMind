export type NotificationTone = 'success' | 'error' | 'info' | 'warning'

export interface NotificationItem {
  id: string
  title: string
  message?: string
  tone: NotificationTone
  diagnostics?: string
}

export interface WorkflowHistoryItem {
  workflowId: string
  query: string
  chartType: string
  status: string
  createdAt: string
  uploadId?: string
}

export type ThemePreference = 'light' | 'dark' | 'system'
