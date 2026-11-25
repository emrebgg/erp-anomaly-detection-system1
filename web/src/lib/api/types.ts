import type { ApiIssue } from './client'

export type Scope = 'included' | 'exempt' | 'unknown'
export type InstitutionType = 'public_hospital' | 'private_hospital' | 'public_entity' | 'private_company' | 'unknown'
export type DataOrigin = 'synthetic_demo' | 'synthetic_model_evidence' | 'user_supplied'

export interface Context {
  country: 'TR' | 'foreign' | 'unknown'
  institution_type: InstitutionType
  procurement_scope: Scope
  budget_scope: Scope
  acceptance_scope: Scope
  acceptance_scope_reference: string
  scope_reference: string
  audit_date: string
  data_origin: DataOrigin
}

export type Row = Record<string, unknown> & { id?: string }

export interface ReviewRequest {
  context: Context
  invoices: Row[]
  payments: Row[]
  orders: Row[]
  receipts: Row[]
  order_lines: Row[]
  invoice_lines: Row[]
  receipt_lines: Row[]
  receipts_complete: boolean
  payments_complete: boolean
  order_lines_complete: boolean
  invoice_lines_complete: boolean
  receipt_lines_complete: boolean
  exception_note: string
  provider: 'template' | 'ollama'
  model_case?: unknown
}

export interface ClientProfile {
  mode: 'local' | 'research'
  version: number
  app_id: string
  app_version: string
  build_id: string
  installation_id: string
  instance_id: string
  storage_id: string
}

export interface Health {
  app_id: string
  version: string
  local_only: boolean
  sources: { ready: boolean; verified_documents: number; total_documents: number }
  storage_path: string
  saved_cases: number
  model_required: boolean
  legal_validation: boolean
  max_import_bytes: number
  max_normalized_bytes: number
  schema_version: number
}

export type ModelState = 'available' | 'model_missing' | 'service_unavailable' | 'not_verified'
export interface ModelStatus {
  version: string
  provider: string
  model: string
  state: ModelState
  model_digest: string | null
  checked_at: string
}

export interface Coverage {
  version: string
  detection_method?: string
  learned_models?: unknown
  supported_stages: { stage: string; controls: string[] }[]
  not_automatically_audited: string[]
  institution_policy?: string
  legal_policy?: string
  known_source_gap?: string
}

export interface Example {
  id: string
  title: string
  payload: ReviewRequest
}

export interface Applicability {
  eligibility: 'candidate' | 'out_of_scope' | 'unknown'
  temporal_status: 'verified' | 'partial' | 'unverified' | 'integrity_failed'
  reasons?: string[]
  transaction_dates?: string[]
  date_resolutions?: { date: string; status: string; verified_through?: string; effective_from?: string; effective_to?: string | null }[]
}

export interface Control {
  id: string
  title: string
  status: 'review_candidate' | 'insufficient_evidence' | 'no_signal'
  evaluated: number
  excluded: number
  limitations: string[]
}

export interface Finding {
  id: string
  control: string
  title: string
  status: 'review_candidate' | 'insufficient_evidence'
  observation: string
  fact_ids: string[]
  legal_references: { source_id: string; connection?: string; applicability?: Applicability }[]
  missing_information: string[]
  alternative_explanations: string[]
  legal_verdict: string
  threshold_pattern?: unknown
}

export interface Fact {
  id: string
  label: string
  value: string
  evidence_ids: string[]
  legal_source?: string
}

export interface Evidence {
  id: string
  table: string
  record: Row
}

export interface SourceCard {
  id: string
  law: string
  article: string
  title: string
  authority?: string
  url?: string
  summary?: string
  mapping_limit?: string
  scope?: string
  effective_from?: string
  effective_to?: string | null
  source_integrity?: string
  verified_through?: string
  accessed_on?: string
  edition?: string
  text_kind?: string
  [k: string]: unknown
}

export type LegalState = 'conditional_concern' | 'context_only' | 'insufficient_basis' | 'no_legal_basis'

export interface Argument {
  id: string
  source_id: string
  role: string
  state: LegalState | string
  law: string
  article: string
  url?: string
  norm_paraphrase?: string
  rule_connection?: string
  conditional_application?: string
  mapping_limit?: string
  applicability?: Applicability
  source_excerpts?: { id: string; text: string; locator?: string | Record<string, unknown> | null }[]
  fact_ids?: string[]
}

export interface TextItem {
  id: string
  text: string
}

export interface ReasoningEntry {
  finding_id: string
  control: string
  state: LegalState
  observation: string
  facts?: Fact[]
  evidence_ids: string[]
  arguments: Argument[]
  questions: TextItem[]
  counterpoints: TextItem[]
  unmapped_reason?: string | null
  selection?: { argument_ids?: string[]; question_ids?: string[]; stance?: string } | null
  selection_origin?: string
}

export interface LegalReasoning {
  version: string
  analysis_sha256: string
  mode: string
  attempts: number
  failure_code: string | null
  entries: ReasoningEntry[]
  coverage: Partial<Record<LegalState, number>>
  generation?: unknown
  rationale_sha256?: string
}

export interface Claim {
  finding_id: string
  statement: string
  source_note?: string
  fact_ids: string[]
  source_ids: string[]
  dimension?: string
}

export interface Explanation {
  mode: 'template_only' | 'llm_draft' | 'template_fallback' | string
  claims: Claim[]
  attempts: number
  reason?: string
}

export interface ModuleCheck {
  id: string
  control: string
  title: string
  status: 'excluded' | 'insufficient_evidence' | 'review_candidate' | 'no_signal' | string
  reason?: string
  observation?: string
  missing_information?: string[]
  facts?: Fact[]
  date?: string
  [k: string]: unknown
}

export interface ModuleEntry {
  finding_id: string
  title: string
  control: string
  status: string
  state?: LegalState | string
  legal_state?: LegalState | string
  observation: string
  facts?: Fact[]
  evidence_ids?: string[]
  arguments?: Argument[]
  questions?: TextItem[]
  counterpoints?: TextItem[]
  missing_information?: string[]
  legal_reference?: { source_id: string; applicability?: Applicability }
  [k: string]: unknown
}

export interface ModuleReview {
  version: string
  base_analysis_sha256?: string
  input: unknown
  input_sha256?: string
  source?: unknown
  checks: ModuleCheck[]
  entries: ModuleEntry[]
  evidence?: { id: string; table?: string; record?: Row; [k: string]: unknown }[]
  limitations?: string[]
  mode?: string
  attempts?: number
  failure_code?: string | null
  review_sha256: string
}

export interface ProcessEvent {
  id: string
  activity: string
  date: string
  table: string
  record_id: string
}
export interface ProcessTrace {
  id: string
  order_id: string
  buyer_id: string
  method: string
  currency: string
  start: string
  end: string
  events: ProcessEvent[]
  waits?: { from: string; to: string; days: number; [k: string]: unknown }[]
  model_eligible?: boolean
  model_exclusions?: string[]
  variant?: string
  [k: string]: unknown
}
export interface ProcessFinding {
  id: string
  process_id: string
  origin: 'workflow_rule' | string
  status: string
  control: string
  reason?: string
  title: string
  event_ids?: string[]
  calculation?: unknown
  basis?: unknown
}
export interface ProcessReview {
  version: string
  analysis_sha256: string
  input: ProcessOptions
  processes: ProcessTrace[]
  unlinked_record_ids: string[]
  findings: ProcessFinding[]
  learning: {
    method: string
    status: string
    models?: { state?: string; cohort?: string[]; [k: string]: unknown }[]
    scores?: { process_id: string; score?: number; [k: string]: unknown }[]
    review_quantile?: number
    [k: string]: unknown
  }
  review_sha256: string
}
export interface ProcessOptions {
  reference: ReviewRequest | null
  calibration_start: string | null
  order_before_invoice: boolean
  acceptance_before_settlement: boolean
  invoice_before_settlement: boolean
}

export interface RationaleBundle {
  version: string
  analysis_sha256: string
  attempts: Record<string, any>[]
  bundle_sha256: string
  [k: string]: unknown
}

export interface AnalysisResult {
  version: string
  case_sha256: string
  context: Context
  controls: Control[]
  findings: Finding[]
  facts: Fact[]
  evidence: Evidence[]
  sources: SourceCard[]
  source_verification?: Record<string, unknown>
  threshold_checks?: Record<string, unknown>[]
  engine_sha256?: string
  analysis_sha256: string
  submitted_exception?: string
  data_completeness?: Record<string, boolean>
  method?: Record<string, unknown>
  explanation?: Explanation
  legal_reasoning?: LegalReasoning
  review_session_id: string
  tender_review?: ModuleReview
  contract_review?: ModuleReview
  payment_review?: ModuleReview
  budget_review?: ModuleReview
  process_review?: ProcessReview
  model_rationales?: RationaleBundle
  rag_rationales?: RationaleBundle
  process_rag_rationales?: RationaleBundle
}

export type CaseStatus = 'open' | 'in_review' | 'awaiting_documents' | 'closed'
export interface CaseMeta {
  id: string
  title: string
  status: CaseStatus
  notes: string
  actor: string
  revision: number
  created_at: string
  updated_at: string
  snapshot_sha256: string
  origin: 'local' | 'backup'
}
export interface CaseHistoryItem {
  revision: number
  kind: 'saved' | 'updated' | 'restored'
  actor: string
  at: string
  details: Record<string, unknown>
}
export interface CaseFull extends CaseMeta {
  snapshot: { input: unknown; result: AnalysisResult; created_at: string; app_version: string; explainer_version?: string }
  history: CaseHistoryItem[]
  current_compatible?: boolean
}
export interface CaseList {
  items: CaseMeta[]
  total: number
  counts: Record<CaseStatus, number>
}
export interface CaseInput {
  version: string
  input: ReviewRequest
  title: string
  process_input?: ProcessOptions
  tender_input?: unknown
  contract_input?: unknown
  payment_input?: unknown
  budget_input?: unknown
}

export interface ImportPreview<T = ReviewRequest> {
  version?: string
  input: T
  input_sha256?: string
  counts?: Record<string, number>
  warnings?: (string | ApiIssue)[]
  warning_count?: number
  notices?: string[]
}

export interface BackupPreview {
  preview_id: string
  new: number
  existing: number
  conflicts: number
  total: number
}

export interface RetrieveMatch {
  source_id: string
  law: string
  article: string
  title: string
  url?: string
  mapping_limit?: string
  applicability?: Applicability
  excerpts: { id: string; text: string; locator?: string | Record<string, unknown> | null }[]
  score: number
  matched_terms?: string[]
}
export interface RetrieveResult {
  status: 'retrieved' | 'abstained'
  matches: RetrieveMatch[]
  excluded?: { source_id: string; reasons: string[] }[]
  [k: string]: unknown
}

export type ModuleKey = 'procurement' | 'tender' | 'contract' | 'payment' | 'budget'
