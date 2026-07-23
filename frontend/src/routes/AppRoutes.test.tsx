import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderApp } from '../test/render'
import { AppRoutes } from './AppRoutes'

vi.mock('../services/workflow', () => ({
  getHealth: vi.fn().mockResolvedValue({ status: 'healthy', framework_version: '1.0.0', available_renderers: ['vega_lite'], registered_workflow_stages: [] }), executeWorkflow: vi.fn(), getExplanation: vi.fn(), getRender: vi.fn(), getValidation: vi.fn(), getWorkflow: vi.fn(), uploadDataset: vi.fn(),
}))

describe('application routes', () => {
  it('renders the dashboard route', async () => {
    renderApp(<AppRoutes />)
    expect(await screen.findByRole('heading', { name: /turn questions into clear/i })).toBeInTheDocument()
  })

  it('renders the not-found route', async () => {
    renderApp(<AppRoutes />, { route: '/missing-page' })
    expect(await screen.findByRole('heading', { name: /slipped off the canvas/i })).toBeInTheDocument()
  })
})
