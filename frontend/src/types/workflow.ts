export type RendererName = 'vega_lite'
export type WorkflowStatus = 'pending' | 'running' | 'completed' | 'failed'

export interface UploadData {
  upload_id: string
  filename: string
  format: 'csv' | 'xlsx' | 'json' | 'parquet'
  size_bytes: number
  checksum: string
}

export interface DatasetPreview {
  filename: string
  columns: string[]
  rows: unknown[][]
  inferredTypes: Record<string, string>
  totalRows: number | null
  truncated: boolean
  warnings: string[]
  sheets: string[]
}

export interface ColumnStatistics {
  numeric: Record<string, unknown> | null
  categorical: Record<string, unknown> | null
  boolean: Record<string, unknown> | null
  temporal: Record<string, unknown> | null
}

export interface DatasetColumn {
  name: string
  physical_type: string
  semantic_type: string
  nullable: boolean
  unique: boolean
  cardinality: number
  statistics: ColumnStatistics
  sample_values: unknown[]
}

export interface DatasetPayload {
  dataset_id: string
  name: string
  source_type: string
  row_count: number
  column_count: number
  columns: DatasetColumn[]
  schema: Record<string, unknown>
  profile: {
    quality_score: number
    duplicate_row_count: number
    memory_usage_bytes: number
    missing_value_summary: Array<{ column: string; count: number; ratio: number }>
    [key: string]: unknown
  }
  metadata: Record<string, unknown>
  relationships: Record<string, unknown>
  raw_dataframe: {
    columns: string[]
    rows: unknown[][]
  }
}

export interface IntentTensorPayload {
  original_query: string
  task: string
  measures: string[]
  dimensions: string[]
  confidence: number
  ambiguity_detected: boolean
  [key: string]: unknown
}

export interface VisualizationPlanPayload {
  recommended_chart: string
  visualization_id?: string
  confidence: number
  warnings: string[]
  planner_metadata: Record<string, unknown>
  recommendations?: VisualizationRecommendationPayload[]
  [key: string]: unknown
}

export interface VisualizationRecommendationPayload {
  visualization_id: string
  display_name: string
  confidence: number
  score: number
  reason: string
  assumptions: string[]
}

export interface ValidationIssue {
  rule_id: string
  severity: 'error' | 'warning' | 'recommendation'
  message: string
  affected_fields: string[]
  suggested_fix: string
}

export interface ValidationReportPayload {
  is_valid: boolean
  overall_score: number
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
  recommendations: ValidationIssue[]
  validation_metadata: {
    rules_executed: number
    rules_passed: number
    rules_failed: number
    total_issues: number
  }
  [key: string]: unknown
}

export interface ExplanationPayload {
  summary: string
  decision_steps: Array<{
    sequence: number
    category: string
    statement: string
    evidence: string[]
  }>
  selected_chart_reason: string
  warnings: string[]
  recommendations: string[]
  [key: string]: unknown
}

export interface RenderableVisualizationPayload {
  chart_type: string
  title: string | null
  description: string | null
  [key: string]: unknown
}

export interface RendererOutputPayload {
  renderer: RendererName
  media_type: string
  specification: Record<string, unknown>
  alternatives?: Array<{
    visualization_id: string
    display_name: string
    confidence: number
    reason: string
    specification: Record<string, unknown>
  }>
}

export interface ExecutionMetadataPayload {
  workflow_id: string
  started_at: string | null
  completed_at: string | null
  duration_ms: number | null
  completed_stages: string[]
  failed_stage: string | null
  framework_version: string
}

export interface WorkflowPayload {
  workflow_id: string
  user_query: string
  renderer_name: RendererName
  status: WorkflowStatus
  dataset: DatasetPayload | null
  intent_tensor: IntentTensorPayload | null
  visualization_plan: VisualizationPlanPayload | null
  validation_report: ValidationReportPayload | null
  explanation: ExplanationPayload | null
  renderable_visualization: RenderableVisualizationPayload | null
  renderer_output: RendererOutputPayload | null
  execution_metadata: ExecutionMetadataPayload
  errors: Array<{ code: string; message: string; stage: string; details: string[] }>
}

export interface WorkflowData {
  workflow: WorkflowPayload
}

export interface ArtifactData<T = Record<string, unknown>> {
  workflow_id: string
  artifact: T
}

export interface HealthData {
  status: 'healthy' | 'degraded'
  framework_version: string
  available_renderers: string[]
  registered_workflow_stages: string[]
  dependencies: Record<string, boolean>
}

export interface VersionData {
  service: string
  api_version: 'v2'
  framework_version: string
}
