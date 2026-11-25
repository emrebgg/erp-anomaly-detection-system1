import { api } from './client'

export type LiveInvoiceState = 'ready' | 'unavailable'
export type LiveInvoiceKind = 'all' | 'candidate' | 'low_score' | 'tp' | 'fp' | 'fn' | 'tn'
export type LiveInvoiceOutcome = 'tp' | 'fp' | 'fn' | 'tn'

export interface LiveInvoiceInfo {
  state: LiveInvoiceState
  reason?: string
  model: {
    name: string
    threshold: number
    model_sha256: string
    original_model_sha256: string
    scope: string
    independent_real_world_test: false
  }
  limits: { max_records: number; max_bytes: number }
  demo: { records: number; source_url: string; license: string }
}

export interface LiveInvoiceMetrics {
  tp: number
  fp: number
  fn: number
  tn: number
  precision: number | null
  recall: number | null
  f1: number | null
  accuracy: number
}

export interface LiveInvoiceSummary {
  records: number
  candidates: number
  low_scores: number
  cold_start: number
  elapsed_seconds: number
  input_sha256: string
  model_sha256: string
  threshold: number
  metrics: LiveInvoiceMetrics | null
  evaluation_scope: string
}

export interface LiveInvoiceRun {
  run_id: string
  status: 'running' | 'completed' | 'failed'
  stage: string
  total: number
  processed: number
  error?: string
  summary?: LiveInvoiceSummary
}

export interface LiveInvoiceRow {
  id: string
  score: number
  predicted: boolean
  buyer_id: string | null
  supplier_id: string | null
  amount: number | null
  timestamp: number
  source_label: boolean | null
  outcome: LiveInvoiceOutcome | null
}

export interface LiveInvoiceRows {
  total: number
  rows: LiveInvoiceRow[]
}

export interface LiveInvoiceRecord {
  run_id: string
  input_sha256: string
  model_sha256: string
  original_model_sha256: string
  explanation_method: 'single_feature_training_baseline_comparison'
  record: Record<string, unknown>
  score: number
  predicted: boolean
  threshold: number
  features: Record<string, unknown>
  context: { label: string; value: number | string | null }[]
  references: Record<string, unknown>[]
  sensitivity: {
    feature: string
    observed: unknown
    baseline: unknown
    score_if_baseline: number
    score_difference: number
  }[]
  explanation_limit: string
  source_label: boolean | null
}

const base = '/api/operator/live-invoices'

export const liveInvoicesApi = {
  info: (signal?: AbortSignal) => api.get<LiveInvoiceInfo>(base, { signal }),
  startDemo: () => api.post<LiveInvoiceRun>(`${base}/demo-runs`, {}),
  startUpload: (records: Record<string, unknown>[]) => api.post<LiveInvoiceRun>(`${base}/runs`, { records }),
  run: (id: string, signal?: AbortSignal) =>
    api.get<LiveInvoiceRun>(`${base}/runs/${encodeURIComponent(id)}`, { signal }),
  rows: (id: string, kind: LiveInvoiceKind, offset: number, limit: number, signal?: AbortSignal) =>
    api.get<LiveInvoiceRows>(`${base}/runs/${encodeURIComponent(id)}/rows`, {
      signal,
      query: { kind, offset, limit },
    }),
  record: (id: string, recordId: string, signal?: AbortSignal) =>
    api.get<LiveInvoiceRecord>(`${base}/runs/${encodeURIComponent(id)}/record`, {
      signal,
      query: { record_id: recordId },
    }),
  exportUrl: (id: string) => `${base}/runs/${encodeURIComponent(id)}/export`,
  templateUrl: () => `${base}/template`,
}
