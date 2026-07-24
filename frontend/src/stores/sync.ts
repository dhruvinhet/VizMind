import { useSettingsStore } from './settingsStore'
import { useWorkflowStore } from './workflowStore'

const PERSISTED_KEYS = new Set(['vizmind-settings', 'vizmind-workflow-session'])

export function installCrossTabSync(): () => void {
  const synchronize = (event: StorageEvent) => {
    if (!event.key || !PERSISTED_KEYS.has(event.key)) return
    if (event.key === 'vizmind-settings') void useSettingsStore.persist.rehydrate()
    if (event.key === 'vizmind-workflow-session') void useWorkflowStore.persist.rehydrate()
  }
  window.addEventListener('storage', synchronize)
  return () => window.removeEventListener('storage', synchronize)
}
