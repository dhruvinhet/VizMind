import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { WorkflowPayload } from '../types/workflow'
import { renderApp } from '../test/render'
import { WorkflowDetailsPage } from './WorkflowDetailsPage'

const renderChart = vi.hoisted(() => vi.fn((_props: unknown) => <p>Chart rendered</p>))
const useWorkflowQuery = vi.hoisted(() => vi.fn())

vi.mock('../features/visualization/VisualizationViewer', () => ({ VisualizationViewer: renderChart }))
vi.mock('../hooks/useWorkflowApi', () => ({ useWorkflowQuery }))

function invalidWorkflow(): WorkflowPayload {
  return {
    workflow_id: 'wf-invalid', user_query: 'Show ghost revenue', renderer_name: 'vega_lite', status: 'failed', errors: [],
    dataset: { dataset_id: 'ds-1', name: 'sales.csv', source_type: 'csv', row_count: 1, column_count: 2, columns: [], schema: {}, profile: { quality_score: 1, duplicate_row_count: 0, memory_usage_bytes: 1, missing_value_summary: [] }, metadata: {}, relationships: {}, raw_dataframe: { columns: ['Region', 'Revenue'], rows: [['North', 10]] } },
    intent_tensor: null,
    visualization_plan: { recommended_chart: 'bar', confidence: 1, warnings: [], planner_metadata: {} },
    validation_report: { is_valid: false, overall_score: 0.5, errors: [{ rule_id: 'dataset', severity: 'error', message: 'Unknown field', affected_fields: ['GhostRevenue'], suggested_fix: 'Choose Revenue' }], warnings: [], recommendations: [], validation_metadata: { rules_executed: 15, rules_passed: 14, rules_failed: 1, total_issues: 1 } },
    explanation: null, renderable_visualization: null,
    renderer_output: { renderer: 'vega_lite', media_type: 'application/json', specification: { mark: 'bar' } },
    execution_metadata: { workflow_id: 'wf-invalid', started_at: null, completed_at: null, duration_ms: 20, completed_stages: ['dataset', 'validation'], failed_stage: 'validation', framework_version: '1.0.0' },
  }
}

describe('WorkflowDetailsPage', () => {
  it('never mounts a renderer for an invalid workflow', async () => {
    renderChart.mockClear()
    useWorkflowQuery.mockReturnValue({ isPending: false, data: { workflow: invalidWorkflow() }, error: null, refetch: vi.fn() })
    renderApp(<Routes><Route path="/workflows/:workflowId" element={<WorkflowDetailsPage />} /></Routes>, { route: '/workflows/wf-invalid' })
    expect(await screen.findByText(/Invalid visualization blocked/i)).toBeInTheDocument()
    expect(renderChart).not.toHaveBeenCalled()
  })

  it('passes ranked recommendations to the visualization viewer', async () => {
    renderChart.mockClear()
    const workflow = invalidWorkflow()
    workflow.status = 'completed'
    workflow.errors = []
    workflow.validation_report = {
      ...workflow.validation_report!,
      is_valid: true,
      overall_score: 1,
      errors: [],
    }
    workflow.visualization_plan = {
      ...workflow.visualization_plan!,
      visualization_id: 'bar',
      recommendations: [
        { visualization_id: 'bar', display_name: 'Bar Chart', confidence: 0.91, score: 91, reason: 'Best comparison view', assumptions: [] },
        { visualization_id: 'dot_plot', display_name: 'Dot Plot', confidence: 0.82, score: 82, reason: 'Compact alternative', assumptions: [] },
      ],
    }
    useWorkflowQuery.mockReturnValue({ isPending: false, data: { workflow }, error: null, refetch: vi.fn() })

    renderApp(<Routes><Route path="/workflows/:workflowId" element={<WorkflowDetailsPage />} /></Routes>, { route: '/workflows/wf-invalid' })

    expect(await screen.findByText('Chart rendered')).toBeInTheDocument()
    expect(renderChart.mock.calls[0]?.[0]).toEqual(
      expect.objectContaining({ recommendations: workflow.visualization_plan.recommendations }),
    )
  })
})
