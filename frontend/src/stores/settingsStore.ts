import { create } from 'zustand'

import { apiClient } from '../services/api'
import type { RendererName } from '../types/workflow'

type Density = 'comfortable' | 'compact'

interface SettingsState {
  apiBaseUrl: string
  renderer: RendererName
  density: Density
  setApiBaseUrl: (url: string) => void
  setRenderer: (renderer: RendererName) => void
  setDensity: (density: Density) => void
}

const initialBaseUrl = import.meta.env.VITE_API_BASE_URL ?? '/api/v2'

export const useSettingsStore = create<SettingsState>((set) => ({
  apiBaseUrl: initialBaseUrl,
  renderer: 'vega_lite',
  density: 'comfortable',
  setApiBaseUrl: (apiBaseUrl) => {
    apiClient.defaults.baseURL = apiBaseUrl
    set({ apiBaseUrl })
  },
  setRenderer: (renderer) => set({ renderer }),
  setDensity: (density) => set({ density }),
}))
