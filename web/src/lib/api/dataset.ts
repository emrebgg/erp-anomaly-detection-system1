import { api } from './client'
import type { LibraryExplanation } from './library'

export interface DatasetEvent {
  event_id: string
  activity: string
  timestamp: string
  resource: string
  source_order: number
}
export interface DatasetCase {
  case_id: string
  purchase_document: string
  item_category: string
  vendor: string
  spend_area: string
  goods_receipt_required: boolean
  events: DatasetEvent[]
}
export interface DatasetProvenance {
  name: string
  citation: string
  source_url: string
  description_url: string
  license: string
  source_sha256: string
  source_cases: number
  source_events: number
  selection: string
  transformations: string
  kind: 'real_public'
  labels_available: boolean
}
export interface DatasetControl {
  id: string
  title: string
  expected: string
  evaluated?: number
  flagged?: number
}
export interface DatasetCatalog {
  provenance: DatasetProvenance
  input_sha256: string
  counts: { cases: number; events: number; purchase_documents: number }
  cases: DatasetCase[]
  controls: DatasetControl[]
}
export interface DatasetFinding {
  id: string
  control: string
  title: string
  expected: string
  observation: string
  facts: { label: string; value: string | number }[]
  evidence_ids: string[]
  focus_event_ids: string[]
  explanation: string
  alternative: string
}
export interface DatasetRow {
  case_id: string
  status: 'excluded' | 'review_candidate' | 'no_signal'
  exclusions: string[]
  findings: DatasetFinding[]
  evaluated_controls: string[]
}
export interface DatasetRun {
  run_id: string
  executed_at: string
  input_sha256: string
  selection_sha256: string
  analysis_sha256: string
  case_ids: string[]
  method: string
  counts: {
    cases: number
    events: number
    candidates: number
    no_signal: number
    excluded: number
    findings: number
  }
  controls: DatasetControl[]
  rows: DatasetRow[]
  provenance: DatasetProvenance
  limitations: string[]
}

export interface FullDatasetInfo {
  persistence?: { state: string; reason: string }
  available: boolean
  counts: { cases: number; events: number; purchase_documents: number }
  source_sha256: string
  provenance: DatasetProvenance
  example_limit: number
  message: string
  current_job_id: string | null
}
export interface FullDatasetRun extends Omit<DatasetRun, 'selection_sha256' | 'case_ids'> {
  scope: 'full_source'
  engine_sha256: string
  duration_seconds: number
  cases: DatasetCase[]
  displayed_counts: Partial<Record<DatasetRow['status'], number>>
}
export interface FullDatasetJob {
  job_id: string
  status: 'running' | 'completed' | 'cancelled' | 'failed'
  stage: 'scanning' | 'verifying' | 'completed' | 'cancelled' | 'failed'
  started_at: string
  processed_cases: number
  processed_events: number
  total_cases: number
  cancel_requested?: boolean
  result?: FullDatasetRun
  error?: string
}

export const fullDatasetApi = {
  info: (signal?: AbortSignal) => api.get<FullDatasetInfo>('/api/operator/dataset-full', { signal }),
  start: () => api.post<FullDatasetJob>('/api/operator/dataset-full/analyze', {}),
  job: (id: string, signal?: AbortSignal) =>
    api.get<FullDatasetJob>(`/api/operator/dataset-full/${id}`, { signal }),
  cancel: (id: string) => api.post<FullDatasetJob>(`/api/operator/dataset-full/${id}/cancel`, {}),
  explanations: (id: string, signal?: AbortSignal) =>
    api.get<{ attempts: LibraryExplanation[]; persistence: { state: string; reason: string }; current_explanation_engine_sha256: string; current_source_adapter_sha256: string }>(
      `/api/operator/dataset-full/${id}/explanations`,
      { signal },
    ),
  explain: (id: string, caseId: string, hash: string) =>
    api.post<LibraryExplanation>(`/api/operator/dataset-full/${id}/explain`, {
      case_id: caseId,
      analysis_sha256: hash,
    }),
}

export const datasetApi = {
  catalog: (signal?: AbortSignal) => api.get<DatasetCatalog>('/api/operator/dataset-demo', { signal }),
  analyze: (caseIds: string[]) =>
    api.post<DatasetRun>('/api/operator/dataset-demo/analyze', { case_ids: caseIds }),
}
