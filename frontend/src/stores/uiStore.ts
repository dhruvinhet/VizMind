import { create } from 'zustand'

import type { NotificationItem, NotificationTone } from '../types/ui'

interface UiState {
  sidebarOpen: boolean
  notifications: NotificationItem[]
  toggleSidebar: () => void
  closeSidebar: () => void
  notify: (title: string, tone?: NotificationTone, message?: string, diagnostics?: string) => void
  dismissNotification: (id: string) => void
}

let notificationSequence = 0

export const useUiStore = create<UiState>((set) => ({
  sidebarOpen: false,
  notifications: [],
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  closeSidebar: () => set({ sidebarOpen: false }),
  notify: (title, tone = 'info', message, diagnostics) => {
    notificationSequence += 1
    const id = `notice-${notificationSequence}`
    set((state) => ({
      notifications: [...state.notifications, { id, title, message, tone, diagnostics }].slice(-5),
    }))
    globalThis.setTimeout(() => {
      set((state) => ({ notifications: state.notifications.filter((item) => item.id !== id) }))
    }, 8_000)
  },
  dismissNotification: (id) => set((state) => ({ notifications: state.notifications.filter((item) => item.id !== id) })),
}))
