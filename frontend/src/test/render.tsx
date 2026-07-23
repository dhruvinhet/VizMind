import { QueryClientProvider } from '@tanstack/react-query'
import { render, type RenderOptions } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import type { ReactElement } from 'react'
import { createQueryClient } from '../app/queryClient'

export function renderApp(ui: ReactElement, { route = '/', ...options }: RenderOptions & { route?: string } = {}) {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false } })
  return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter></QueryClientProvider>, options)
}
