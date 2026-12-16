import { api } from './client'

export interface LibraryDataset {
  id: string
  name: string
  family_id: string
  kind: string
  source_url: string
  license: string
  cases: number
  source_records: number
  events: number
  available: boolean
  input_file?: string
  input_sha256?: string
  route?: string
  module: string | null
  selection: string
  labels_available: boolean
  redistributable?: boolean
}
export interface CoverageStep {
  state: string
  reason?: string
  calibrated_edges?: number
  source_events?: number
  calls?: number
  accepted?: number
  transitions?: {
    stratum: string[]
    from: string
    to: string
    source_rows: number
    min_days: number
    max_days: number
    calibration_groups: number
  }[]
}
export interface LibraryFinding {
  id: string
  control: string
  origin: string
  title: string
  status: string
  expected?: string
  observation: string
  explanation: string
  facts: { label: string; value: unknown }[]
  evidence_ids: string[]
  source_ids?: string[]
  alternative?: string
  local_sensitivity?: LocalSensitivity
}
export interface LocalSensitivity {
  method: string
  state: 'measured' | 'no_single_field_response'
  fields: {
    field: string
    observed: Record<string, number | string>
    reference: Record<string, number | string>
    score_with_reference: number | string
    score_delta: number | string
    direction: 'raises_score' | 'lowers_score'
  }[]
  causal: false
  additive: false
  original_records_changed: false
}
export interface LibraryRow {
  case_id: string
  status: string
  findings: LibraryFinding[]
  model_scored: boolean
}
export interface LibraryMetrics {
  tp: number
  fp: number
  tn: number
  fn: number
  labeled_scored_cases: number
  precision: string | null
  recall: string | null
  f1?: string | null
  average_precision?: string | null
  false_positive_rate?: string | null
  positive_support?: number
  negative_support?: number
  target_precision_recall_80_met?: boolean
}
export interface PerformanceMetrics extends LibraryMetrics {
  accuracy: string | null
  balanced_accuracy: string | null
  specificity: string | null
  false_negative_rate: string | null
  no_alarm_accuracy: string | null
  positive_prevalence: string | null
  unknown_labels_excluded: number
}
export interface PerformanceCandidate {
  threshold: string
  precision: string
  recall: string
  f1: string
  average_precision: string
  target_80_met: boolean
}
export interface PerformanceDataset {
  source: LibraryDataset
  measurement_state: string
  reason: string | null
  metrics: PerformanceMetrics | null
  baseline: PerformanceMetrics | null
  model: Partial<LibraryReport['model']> & {
    selected_candidate?: string
    reference_training?: string
    candidates?: Record<string, PerformanceCandidate>
    selection?: PerformanceCandidate
  }
  counts: Record<string, number>
  coverage: Record<string, CoverageStep>
  analysis_sha256: string | null
  input_sha256: string | null
  llm: {
    models: string[]
    calls: number
    accepted: number
    cases: number
    semantic_accuracy: null
    legal_accuracy: null
  }
}
export interface PerformanceView {
  version: string
  state: 'not_run' | LibraryJob['status']
  run_id: string | null
  started_at: string | null
  processed: number
  total: number
  error: string | null
  datasets: PerformanceDataset[]
  semantic_accuracy: null
  legal_accuracy: null
  independent_blind_test: false
  metric_references: string[]
}
export type PerformanceOutcome = 'tp' | 'fp' | 'tn' | 'fn'
export interface ModelTrial {
  version: string
  independent_blind_test: false
  live_models_changed: false
  frozen_selection_sha256: string
  datasets: {
    dataset_id: string
    source_name: string
    source_kind: string
    partition_group_counts: Record<string, number>
    selected: { baseline: string; expanded: string }
    candidates: Record<string, PerformanceCandidate>
    evaluation: { baseline: PerformanceMetrics; expanded: PerformanceMetrics }
  }[]
}
export interface ModelTrialV5 {
  version: string
  independent_blind_test: false
  live_models_changed: false
  selection_uses_evaluation_labels: false
  legal_validation: false
  semantic_validation: false
  datasets: {
    dataset_id: string
    source_name: string
    source_kind: string
    selected_model: string
    selected_candidate: string
    reference_training: string
    baseline: PerformanceMetrics
    evaluation: PerformanceMetrics
    elapsed_seconds: number
  }[]
}
export interface PerformanceCases {
  dataset_id: string
  analysis_sha256: string
  outcome: PerformanceOutcome
  total: number
  offset: number
  rows: { case_id: string; label: boolean; predicted: boolean; outcome: PerformanceOutcome }[]
  labels_used_to_change_predictions: false
}
export interface LibraryReport {
  dataset_id: string
  input_sha256: string
  analysis_sha256: string
  engine_sha256: string
  counts: Record<string, number>
  coverage: Record<string, CoverageStep>
  model: {
    state: string
    method?: string
    threshold?: string
    train_used?: number
    calibration_used?: number
    scored_cases?: number
    score_unit?: string
    split_counts?: Record<string, number>
    tree_sha256?: string
    labels_used_for_training?: boolean
    partition_group_counts?: Record<string, number>
    split?: string
    baseline?: { method?: string; evaluation: LibraryMetrics }
    supervised_attempt?: { state: string; reason: string }
  }
  evaluation: LibraryMetrics | null
  rows: LibraryRow[]
  total_filtered: number
  offset: number
  limitations: string[]
}
export interface LibraryJob {
  run_id: string
  status: 'running' | 'completed' | 'failed' | 'cancelled'
  stage: string
  dataset_ids: string[]
  active_dataset: string | null
  processed: number
  total: number
  datasets: LibraryReport[]
  error?: string
  persistence?: { state: string; reason: string }
  previous_completed_run_id?: string | null
}
export interface LibraryHistory {
  runs: { run_id: string; saved_at: string }[]
  total: number
}
export interface LibraryDetail {
  explanation_current?: boolean | null
  explanation?: LibraryExplanation | null
  latest_explanation_failure_code?: string | null
  case: {
    id: string
    module?: string
    input?: unknown
    values?: Record<string, unknown>
    records?: { id: string; table: string; values: unknown }[]
    learning_context_records?: { id: string; table: string; values: unknown }[]
    learning_values?: Record<string, unknown>
    events?: { id: string; activity: string; timestamp: string; record_id: string }[]
  }
  row: LibraryRow
  analysis_sha256: string
  native_result: {
    evidence?: { id: string; table: string; record: { id?: string; [key: string]: unknown } }[]
  } | null
  rag: { state: string; reason?: string; matches: Record<string, unknown>[]; packet_sha256?: string }
}
export interface LibraryExplanation {
  explanation_engine_sha256?: string
  source_adapter_sha256?: string
  state: 'accepted' | 'failed'
  case_id: string
  analysis_sha256: string
  explanation_sha256: string
  failure_code?: string
  legal_scope?: string
  generation_method: string
  quantitative_restatement_allowed?: boolean
  draft?: {
    title: string
    text: string
    legal_context?: string
    missing_information?: string
    source_ids?: string[]
    facts: { label: string; value: unknown }[]
    evidence_ids: string[]
  }[]
  legal_sources?: unknown[]
  elapsed_seconds: string
}
const root = '/api/operator/dataset-library'
const path = (run: string, dataset: string) =>
  `${root}/runs/${encodeURIComponent(run)}/datasets/${encodeURIComponent(dataset)}`
export const libraryApi = {
  modelTrial: (signal?: AbortSignal) => api.get<ModelTrial>(`${root}/performance/trial`, { signal }),
  modelTrialV5: (signal?: AbortSignal) => api.get<ModelTrialV5>(`${root}/performance/trial-v5`, { signal }),
  performance: (signal?: AbortSignal) => api.get<PerformanceView>(`${root}/performance`, { signal }),
  performanceCases: (
    run: string,
    dataset: string,
    outcome: PerformanceOutcome,
    offset: number,
    signal?: AbortSignal,
  ) =>
    api.get<PerformanceCases>(
      `${root}/performance/cases?${new URLSearchParams({ run_id: run, dataset, outcome, offset: String(offset) })}`,
      { signal },
    ),
  catalog: (signal?: AbortSignal) =>
    api.get<{
      datasets: LibraryDataset[]
      family_count: number
      current_run_id: string | null
      persistence?: { state: string; reason: string }
    }>(root, {
      signal,
    }),
  start: (ids: string[]) => api.post<LibraryJob>(`${root}/runs`, { dataset_ids: ids }),
  history: (offset: number, limit: number, signal?: AbortSignal) =>
    api.get<LibraryHistory>(`${root}/history`, { query: { offset, limit }, signal }),
  openHistory: (id: string) => api.post<{ run_id: string }>(`${root}/history/${id}/open`, {}),
  job: (id: string, signal?: AbortSignal) => api.get<LibraryJob>(`${root}/runs/${id}`, { signal }),
  cancel: (id: string) => api.post<LibraryJob>(`${root}/runs/${id}/cancel`, {}),
  restorePrevious: (id: string) => api.post<{ run_id: string }>(`${root}/runs/${id}/restore-previous`, {}),
  report: (
    run: string,
    dataset: string,
    status: string,
    offset: number,
    search: string,
    signal?: AbortSignal,
  ) =>
    api.get<LibraryReport>(
      `${path(run, dataset)}?${new URLSearchParams({ status, offset: String(offset), q: search })}`,
      { signal },
    ),
  detail: (run: string, dataset: string, id: string, signal?: AbortSignal) =>
    api.get<LibraryDetail>(`${path(run, dataset)}/case?${new URLSearchParams({ case_id: id })}`, { signal }),
  export: (run: string, dataset: string) => api.get<unknown>(`${path(run, dataset)}/export`),
  inputUrl: (dataset: string) => `${root}/datasets/${encodeURIComponent(dataset)}/input`,
  explain: (run: string, dataset: string, id: string, hash: string) =>
    api.post<LibraryExplanation>(`${path(run, dataset)}/explain`, { case_id: id, analysis_sha256: hash }),
}
