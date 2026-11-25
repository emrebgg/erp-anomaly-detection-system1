import { api } from './client'
import type { LiveInvoiceRecord, LiveInvoiceSummary } from './liveInvoices'
import type { ScopeCheck } from '@/features/invoiceWorkflow/ScopeMatrix'
export interface WorkflowRun {
  id: string
  title: string
  state: string
  total: number
  processed: number
  error: string | null
  created_at: string
}
export interface DraftJob {
  id: string
  run_id: string
  status: string
  stage: string
  total: number
  processed: number
  accepted: number
  failed: number
  error: string | null
}
export interface WorkflowSummary extends WorkflowRun {
  dossiers: number
  model_candidate_dossiers: number
  manual_review_dossiers: number
  llm_accepted: number
  llm_failed: number
  human_complete: number
  legal_scope_abstentions: number
  rag_retrieved: number
  reports_available: number
  scan: LiveInvoiceSummary
  jobs: DraftJob[]
}
export interface Dossier {
  revision: number
  packet: {
    record_id: string
    run_id: string
    prepared_at: string
    packet_sha256: string
    input_sha256: string
    model_sha256: string
    inference: LiveInvoiceRecord
    scope_checks: ScopeCheck[]
    observation: string
    follow_up: string
    rag: { state: string; reason: string; retrieval_performed: false; matches: unknown[] }
    observations: { id: string; label: string; state: string; value: number }[]
  }
  attempts: {
    state: string
    case_id: string
    analysis_sha256: string
    explanation_sha256: string
    executed_at: string
    binding_validation: boolean
    failure_code?: string
    model_identity?: { model: string; model_digest: string; local: boolean }
    draft?: {
      text: string
      legal_context: string
      missing_information: string
      evidence_ids: string[]
      source_ids: string[]
    }[]
    request: { model: string }
    responses: unknown[]
  }[]
  review: {
    reviewer: string
    notes: string
    answers: Record<string, string>
    status: string
    reviewed_explanation_sha256: string
  }
  history: { revision: number; kind: string; at: string }[]
}
const base = '/api/operator/invoice-dossiers'
const run = (id: string) => `${base}/runs/${encodeURIComponent(id)}`
export const invoiceWorkflowApi = {
  index: (signal?: AbortSignal) =>
    api.get<{
      available: boolean
      runs: WorkflowRun[]
      preparing_run_id: string | null
      preparation_error: { run_id: string; message: string } | null
    }>(base, { signal }),
  prepare: (id: string, record_ids: string[] = [], title = 'Canlı fatura incelemesi') =>
    api.post<{ run_id: string; state: string }>(`${run(id)}/prepare`, { title, record_ids }),
  summary: (id: string, signal?: AbortSignal) => api.get<WorkflowSummary>(run(id), { signal }),
  records: (id: string, offset: number, signal?: AbortSignal) =>
    api.get<{
      total: number
      rows: { record_id: string; revision: number; llm_state: string; human_state: string }[]
    }>(`${run(id)}/records`, { signal, query: { offset, limit: 30 } }),
  record: (id: string, record_id: string, signal?: AbortSignal) =>
    api.get<Dossier>(`${run(id)}/record`, { signal, query: { record_id } }),
  drafts: (id: string, max_items: number, record_ids: string[] | null = null, retry_failed = false) =>
    api.post<DraftJob>(`${run(id)}/drafts`, { record_ids, max_items, retry_failed }),
  cancel: (id: string) => api.post<DraftJob>(`${base}/jobs/${encodeURIComponent(id)}/cancel`, {}),
  review: (
    id: string,
    body: {
      record_id: string
      expected_revision: number
      expected_basis_sha256: string
      reviewer: string
      notes: string
      answers: Record<string, string>
    },
  ) => api.post<Dossier>(`${run(id)}/review`, body),
  report: (id: string, record_id: string) => `${run(id)}/report?${new URLSearchParams({ record_id })}`,
  recordDownload: (id: string, record_id: string) =>
    `${run(id)}/record?${new URLSearchParams({ record_id })}`,
  export: (id: string) => `${run(id)}/export`,
}
