export type ErpsimOutcome = 'tp' | 'fp' | 'fn' | 'tn'

export interface ErpsimMetric {
  precision: number | null
  recall: number | null
  f1: number | null
  average_precision: number | null
  tp: number
  fp: number
  fn: number
  tn: number
  alarms: number
  records: number
  precision_interval95: [number, number] | null
  recall_interval95: [number, number] | null
}

export interface ErpsimFold {
  fold: string | number
  train_documents: number
  validation_documents: number
  train_positive_documents: number
  validation_positive_documents: number
  [key: string]: unknown
}

export interface ErpsimReport {
  analysis_id: string
  evaluation_kind: string
  scope_note: string
  limitations: string[]
  protocol: Record<string, unknown> & { evaluation_status: string }
  development: {
    rows: number
    documents: number
    positive_documents: number
    positive_rows: number
    folds: ErpsimFold[]
  }
  selected_model: string
  thresholds: Record<string, number>
  oof_metrics: Record<string, ErpsimMetric>
  test: {
    rows: number
    documents: number
    positive_rows: number
    positive_documents: number
    model_metrics: Record<string, ErpsimMetric>
    scenario_recall: { scenario: string; positive_documents: number; detected_documents: number; recall: number | null }[]
  }
  normal_stress: {
    rows: number
    documents: number
    model_metrics: Record<string, ErpsimMetric>
  }
  baseline: {
    document_metrics: ErpsimMetric
    selected_model: string
  }
  candidates: string[]
}

export interface ErpsimExample {
  document_id: string
  score: number
  flag: boolean
  is_fraud: boolean
  source_rows: number
  positive_source_rows: number
  positive_scenarios: string[]
}

export interface ErpsimExamplesPage {
  analysis_id: string
  model: string
  total: number
  page: number
  pages: number
  items: ErpsimExample[]
}

export interface ErpsimModelScore {
  score: number
  threshold: number
  flag: boolean
}

export interface ErpsimEvidence {
  analysis_id: string
  document_id: string
  selected_model: string
  experiment_selected_model: string
  threshold: number
  score: number
  flag: boolean
  is_fraud: boolean
  positive_scenarios: string[]
  model_scores: Record<string, ErpsimModelScore>
  feature_values: Record<string, unknown>
  source_rows_total: number
  source_rows: Record<string, unknown>[]
  scope_note: string
  limitations: string[]
}

export function erpsimExamplesUrl(outcome: ErpsimOutcome, page: number, pageSize = 20, model = 'selected'): string {
  const params = new URLSearchParams({ outcome, page: String(page), page_size: String(pageSize), model })
  return `/api/erpsim-context/examples?${params.toString()}`
}

export function erpsimEvidenceUrl(documentId: string, model = 'selected'): string {
  const params = new URLSearchParams({ model })
  return `/api/erpsim-context/evidence/${encodeURIComponent(documentId)}?${params.toString()}`
}
