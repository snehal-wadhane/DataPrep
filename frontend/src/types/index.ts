export type UserRole = 'admin' | 'analyst' | 'viewer'

export interface User {
  id: number
  email: string
  full_name: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface AuthToken {
  access_token: string
  token_type: string
  user: User
}

export type DatasetStatus = 'pending' | 'parsing' | 'parsed' | 'cleaning' | 'cleaned' | 'error'
export type FileType = 'csv' | 'excel' | 'json' | 'jsonl' | 'xml' | 'yaml' | 'pdf' | 'txt' | 'docx' | 'image' | 'tsv'

export interface SchemaColumn {
  name: string
  dtype: string
  null_count: number
  null_pct: number
  unique_count: number
  sample_values: string[]
  min?: number
  max?: number
  mean?: number
  std?: number
}

export interface CleaningAction {
  action_type: string
  column: string | null
  description: string
  rows_affected: number
  before_value: string | null
  after_value: string | null
  confidence: number
  timestamp: string
}

export interface Dataset {
  id: number
  name: string
  original_filename: string
  file_type: FileType
  file_size: number
  status: DatasetStatus
  row_count: number | null
  column_count: number | null
  schema_info: SchemaColumn[] | null
  cleaning_log: CleaningAction[] | null
  quality_score: number | null
  null_percentage_before: number | null
  null_percentage_after: number | null
  duplicate_count: number | null
  error_message: string | null
  owner_id: number
  created_at: string
  updated_at: string | null
}

export interface DatasetPreview {
  id: number
  name: string
  columns: string[]
  rows: Record<string, string>[]
  total_rows: number
  page: number
  page_size: number
}

export type AnomalySeverity = 'low' | 'medium' | 'high'
export type AnomalyStatus = 'pending' | 'approved' | 'rejected'

export interface AnomalyFlag {
  id: number
  dataset_id: number
  row_index: number | null
  column_name: string | null
  value: string | null
  reason: string
  severity: AnomalySeverity
  status: AnomalyStatus
  fraud_score: number | null
  anomaly_type: string | null
  created_at: string
}

export type EstimationModel = 'regression' | 'time_series' | 'statistical' | 'boq'
export type EstimationStatus = 'pending' | 'running' | 'done' | 'error'

export interface EstimationCreate {
  dataset_id: number
  model_type: EstimationModel
  target_column?: string
  feature_columns?: string[]
  config?: Record<string, unknown>
}

export interface Estimation {
  id: number
  dataset_id: number
  owner_id: number
  model_type: EstimationModel
  target_column: string | null
  feature_columns: string[] | null
  config: Record<string, unknown> | null
  status: EstimationStatus
  progress: number
  predictions: { index: number; actual?: number; predicted?: number; value?: number }[] | null
  metrics: Record<string, number> | null
  feature_importance: Record<string, number> | null
  scenario_analysis: { pessimistic: number; base: number; optimistic: number } | null
  charts_data: Record<string, unknown> | null
  summary: string | null
  error_message: string | null
  created_at: string
  updated_at: string | null
}

export type ReportTemplate = 'standard' | 'executive' | 'detailed' | 'government'
export type ReportStatus = 'pending' | 'generating' | 'done' | 'error'

export interface ReportCreate {
  dataset_id: number
  estimation_id?: number
  title: string
  template: ReportTemplate
  language: string
}

export interface Report {
  id: number
  dataset_id: number
  estimation_id: number | null
  owner_id: number
  title: string
  template: ReportTemplate
  language: string
  status: ReportStatus
  pdf_path: string | null
  docx_path: string | null
  pptx_path: string | null
  narrative: string | null
  sections: Array<{ title: string; body: string; icon: string }> | null
  error_message: string | null
  created_at: string
  updated_at: string | null
}

// ── Image Processing ──────────────────────────────────────────────────────────
export type ImageJobStatus = 'pending' | 'running' | 'done' | 'error'

export interface PipelineConfig {
  resize_width: number
  resize_height: number
  noise_method: 'none' | 'gaussian' | 'median' | 'bilateral'
  noise_kernel: number
  color_space: 'rgb' | 'grayscale' | 'hsv' | 'lab'
  segmentation_method: 'otsu' | 'canny' | 'both'
  features: string[]
  detect_faces: boolean
  detect_contours: boolean
  dominant_colors: boolean
}

export interface StageResult {
  status: 'done' | 'skipped' | 'error'
  stats: Record<string, unknown>
  preview?: string | null
  mask_preview?: string | null
  edge_preview?: string | null
  histogram_data?: Record<string, number[]>
  stats_data?: Record<string, { mean: number; std: number; skew: number; kurtosis: number }>
  face_count?: number
  contours?: { area: number; bbox: number[] }[]
  dominant_colours?: { hex: string; rgb: number[]; pct: number }[]
}

export interface ImageJob {
  id: number
  dataset_id: number
  owner_id: number
  status: ImageJobStatus
  progress: number
  pipeline_config: Partial<PipelineConfig> | null
  stage_results: {
    acquisition?: StageResult
    preprocessing?: StageResult
    segmentation?: StageResult
    features?: StageResult
    detection?: StageResult
    postprocess?: StageResult
  } | null
  output_csv_path: string | null
  error_message: string | null
  created_at: string
  updated_at: string | null
}

export interface DashboardStats {
  total_datasets: number
  datasets_today: number
  avg_quality_score: number
  total_anomalies: number
  pending_review: number
  total_reports: number
  hours_saved: number
  recent_activity: {
    dataset_id: number
    dataset_name: string
    action: string
    timestamp: string
  }[]
  anomaly_breakdown: { type: string; count: number }[]
}

export interface QualityTrend {
  trend: {
    index: number
    dataset_id: number
    name: string
    quality_score: number
    created_at: string
  }[]
}
