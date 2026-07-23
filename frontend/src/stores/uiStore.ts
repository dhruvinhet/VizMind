import { create } from 'zustand'

import type { NotificationItem, NotificationTone } from '../types/ui'

interface UiState {
  sidebarOpen: boolean
  loadingMessage: string | null
  notifications: NotificationItem[]
  toggleSidebar: () => void
  closeSidebar: () => void
  setLoading: (message: string | null) => void
  notify: (title: string, tone?: NotificationTone, message?: string) => void
  dismissNotification: (id: string) => void
}

let notificationSequence = 0

export const useUiStore = create<UiState>((set) => ({
  sidebarOpen: false,
  loadingMessage: null,
  notifications: [],
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  closeSidebar: () => set({ sidebarOpen: false }),
  setLoading: (loadingMessage) => set({ loadingMessage }),
  notify: (title, tone = 'info', message) => {
    notificationSequence += 1
    set((state) => ({
      notifications: [...state.notifications, { id: `notice-${notificationSequence}`, title, message, tone }],
    }))
  },
  dismissNotification: (id) => set((state) => ({ notifications: state.notifications.filter((item) => item.id !== id) })),
}))
