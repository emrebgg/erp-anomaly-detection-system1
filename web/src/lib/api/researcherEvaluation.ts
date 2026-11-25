import { api } from './client'
import type { Dossier } from './invoiceWorkflow'
import type { ReviewValue } from '@/features/invoiceWorkflow/ReviewForm'
import type { SampleEntry } from '@/features/researcherEvaluation/SampleNavigator'
import type { CheckResult } from '@/features/researcherEvaluation/CheckResults'

export interface ResearchForm extends ReviewValue {
  id: string | null
  status: string
  basis_sha256: string
  role: 'project_researcher'
}
export interface ResearchRecord {
  ordinal: number
  record_id: string
  inference: Omit<Dossier['packet']['inference'], 'source_label'>
  observation: string
  follow_up: string
  scope_checks: Dossier['packet']['scope_checks']
  rag: Dossier['packet']['rag']
  draft_state: string
  execution: {
    model_identity: { model: string; model_digest: string }
    executed_at: string
    elapsed_seconds: string
    receipt_sha256: string
    response_count: number
  } | null
  drafts: NonNullable<Dossier['attempts'][number]['draft']>
  basis_sha256: string
  researcher_review: ResearchForm
  target_labels_hidden: boolean
  source_label?: boolean
  outcome?: string
  automatic_checks: { checks: CheckResult[]; numeric_details: unknown } | null
  audit_stale: boolean
}
export interface ResearchState {
  sample: {
    id: string
    actual_size: number
    target_size: number
    sufficient_support: boolean
    manifest_sha256: string
    seed: number
    entries: SampleEntry[]
    target_labels_hidden: boolean
    reveal: { created_at: string } | null
  } | null
  audit: {
    created_at: string
    dossiers_checked: number
    actual_model_texts_checked: number
    without_accepted_model_text: number
    unavailable_dossiers: number
    records_with_flags: number
    check_status_counts: Record<string, number>
  } | null
  audit_stale: boolean
  job: { state: string; kind: string; total: number; processed: number; error: string | null } | null
}
const path = (run: string) => `/api/operator/invoice-dossiers/runs/${encodeURIComponent(run)}/evaluation`
export const researcherApi = {
  state: (run: string, signal?: AbortSignal) => api.get<ResearchState>(path(run), { signal }),
  record: (run: string, record_id: string, signal?: AbortSignal) =>
    api.get<ResearchRecord>(`${path(run)}/record`, { signal, query: { record_id } }),
  action: (run: string, action: 'prepare' | 'audit' | 'drafts' | 'reveal') =>
    api.post(`${path(run)}/${action}`, {}),
  review: (run: string, record: ResearchRecord, value: ReviewValue) =>
    api.post<ResearchRecord>(`${path(run)}/review`, {
      record_id: record.record_id,
      expected_basis_sha256: record.basis_sha256,
      expected_review_id: record.researcher_review.id,
      ...value,
    }),
  bundle: (run: string) => `${path(run)}/bundle`,
  receipt: (run: string, record_id: string) => `${path(run)}/receipt?${new URLSearchParams({ record_id })}`,
  auditDownload: (run: string) => `${path(run)}/audit-export`,
}
