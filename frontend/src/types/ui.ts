export type NotificationTone = 'success' | 'error' | 'info' | 'warning'

export interface NotificationItem {
  id: string
  title: string
  message?: string
  tone: NotificationTone
}

export interface WorkflowHistoryItem {
  workflowId: string
  query: string
  chartType: string
  status: string
  createdAt: string
}
