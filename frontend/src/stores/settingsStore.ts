import { create } from 'zustand'
import { persist } from 'zustand/middleware'

import { apiClient } from '../services/api'
import type { RendererName } from '../types/workflow'
import type { ThemePreference } from '../types/ui'

type Density = 'comfortable' | 'compact'

interface SettingsState {
  apiBaseUrl: string
  renderer: RendererName
  density: Density
  theme: ThemePreference
  setApiBaseUrl: (url: string) => void
  setRenderer: (renderer: RendererName) => void
  setDensity: (density: Density) => void
  setTheme: (theme: ThemePreference) => void
}

const initialBaseUrl = import.meta.env.VITE_API_BASE_URL ?? '/api/v2'

export function isValidApiBaseUrl(value: string): boolean {
  if (value.startsWith('/')) return value.startsWith('/api/')
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

export const useSettingsStore = create<SettingsState>()(persist((set) => ({
  apiBaseUrl: initialBaseUrl,
  renderer: 'vega_lite',
  density: 'comfortable',
  theme: 'system',
  setApiBaseUrl: (apiBaseUrl) => {
    if (!isValidApiBaseUrl(apiBaseUrl)) return
    apiClient.defaults.baseURL = apiBaseUrl
    set({ apiBaseUrl })
  },
  setRenderer: (renderer) => set({ renderer }),
  setDensity: (density) => set({ density }),
  setTheme: (theme) => set({ theme }),
}), {
  name: 'vizmind-settings',
  version: 1,
  onRehydrateStorage: () => (state) => {
    if (state && isValidApiBaseUrl(state.apiBaseUrl)) apiClient.defaults.baseURL = state.apiBaseUrl
  },
}))
