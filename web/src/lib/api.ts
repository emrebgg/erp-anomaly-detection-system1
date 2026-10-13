// Typed client for the FastAPI layer in ledger_api/. Operational payloads use `name`
// for display texts; a `label` key would mean the publisher's label and never appears here.

export type TierKey = 'high' | 'medium' | 'watch' | 'none'
export type Verdict = 'anomaly' | 'normal' | 'uncertain'

export interface Tier {
  key: Exclude<TierKey, 'none'>
  name: string
  mode: string
  threshold: number
}

export interface DatasetInfo {
  key: string
  name: string
  entries: number
  audit_as_of: string
  uploaded: boolean
}

export interface Meta {
  model: {
    artifact: string
    name: string
    components: { detector: string; name: string }[]
    feature_count: number
    tie_break: { rule_choice: string; preferred: string; reason: string } | null
  }
  system2_used: boolean
  tiers: Tier[]
  source: { name: string; doi: string; license: string; journal_entries: number; posting_lines: number }
  required_fields: string[]
  max_upload_rows: number
  datasets: DatasetInfo[]
}

export interface EntryRow {
  entry_id: string
  score: number
  tier: TierKey
  tier_label: string | null
  detector: string
  detector_label: string
  user: string | null
  entered: string | null
  document_date: string | null
  gross: number | null
  line_count: number | null
  ref: string | null
  /** Optional complete unique references returned by the API; `ref` is the legacy first reference. */
  refs?: string[]
  /** Optional complete user set for entries with mixed-line operators. */
  users?: string[]
  text: string | null
  review: Verdict | null
}

export interface Summary {
  dataset: { key: string; name: string; audit_as_of: string; warnings: string[] }
  total: number
  alarms: number
  tiers: Partial<Record<Exclude<TierKey, 'none'>, number>>
  alarm_gross: number | null
  reviewed_alarms: number
  unresolved_reference_entries: number
  by_month: { month: string; entries: number; alarms: number }[]
  by_user: { user: string; entries: number; alarms: number }[]
  by_channel: { detector: string; name: string; alarms: number }[]
  top: EntryRow[]
}

export interface EntryPage {
  total: number
  page: number
  page_size: number
  items: EntryRow[]
}

export interface Line {
  posting_id: string
  document_date: string | null
  posting_date: string | null
  entered_date: string | null
  gl_account: number | string | null
  gl_account_name?: string | null
  amount: number | null
  cd_flag: string | null
  user: string | null
  tax_rate: number | null
  ref_id: string | null
  text?: string | null
}

export interface LinkedEntry {
  entry_id: string
  relation: 'target' | 'source'
  available: boolean
  user: string | null
  users?: string[]
  entered: string | null
  gross: number | null
  tier: TierKey | null
  score: number | null
  lines: Line[]
}

export interface ExplanationItem {
  name: string
  feature: string
  value: number | null
  contribution?: number | null
}

export interface ReviewDetail {
  verdict: Verdict
  note: string
  reviewer: string
  updated_at: string
}

export interface ReviewHistory {
  items: ReviewDetail[]
}

export interface EntryDetail extends EntryRow {
  dataset: string
  audit_as_of: string
  warnings?: string[]
  thresholds: Partial<Record<Exclude<TierKey, 'none'>, number>>
  lines: Line[]
  linked: LinkedEntry[]
  components: { detector: string; name: string; score: number | null }[]
  indicators: { key: string; name: string; value: number | null }[]
  explanation: { kind: 'model' | 'control'; note: string; items: ExplanationItem[] }
  review_detail: ReviewDetail | null
  provenance?: EvidenceProvenance
}

export interface EvidenceProvenance {
  schema_version?: string
  company_id?: string
  input_sha256?: string
  model_sha256?: string
  preprocessing_version?: string
  history_scope?: string
  audit_as_of?: string
  analysis_id?: string
}

export interface EvidencePacket {
  provenance?: EvidenceProvenance
  warnings?: string[]
}

export interface Counts {
  precision: number
  recall: number
  f1: number
  average_precision: number
  true_positive: number
  false_positive: number
  false_negative: number
}

export interface TypeRecall {
  marking: number
  name: string
  support: number
  detected: number
  recall: number
}

export interface EvaluationMode {
  tier: Exclude<TierKey, 'none'>
  mode: string
  name: string
  tier_label: string
  threshold: number
  validation: Counts
  test: Counts
  confidence_95: { precision: [number, number]; recall: [number, number] }
  per_type: TypeRecall[]
}

export interface LabelledRow extends EntryRow {
  marking: number
  marking_name: string | null
  structure: string | null
  same_user_unilateral: boolean
}

export interface Replication extends Counts {
  seed: number
  name: string
  released: boolean
  documents: number
  positives: number
  confidence_95: { precision: [number, number]; recall: [number, number] }
  per_type: TypeRecall[]
}

export interface Evaluation {
  period: string
  entries: number
  positives: number
  holdout_note: string
  tier: string
  threshold: number
  modes: EvaluationMode[]
  history: ({ name: string; released: boolean } & Counts)[]
  replications: Replication[]
  structure_diagnostic: {
    positives: number
    same_user_unilateral_count: number
    structure: Record<string, number>
    note: string
    is_proven_recall_bound: false
  }
  missed: LabelledRow[]
  false_alarms: LabelledRow[]
  validation_selection: Record<
    string,
    { precision: number; recall: number; f1: number; threshold: number; true_positive: number; false_positive: number; false_negative: number }
  >
  review_budgets: { requested_budget: number; reviewed: number; true_positive: number; false_positive: number; precision: number; recall: number; type_coverage: number; types_present: number }[]
  controls: { reference: { flags: number; true: number } | null; hours: { train: { flags: number; true: number }; h1: { flags: number; true: number } } | null }
  limitations: string[]
  selected_model: string
}

export interface UploadResult {
  key: string
  name: string
  entries: number
  alarms: number
  audit_as_of: string
  warnings: string[]
}

export interface UploadJob {
  id: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress: number
  phase: string
  created_at: string
  finished_at?: string | null
  result?: UploadResult | null
  error?: string | null
}

export interface RealDataSummary {
  analysis_id?: string
  dataset: Record<string, unknown>
  source_integrity: Record<string, unknown>
  candidate_count: number
  process_deviation_candidate_count: number
  statistical_outlier_candidate_count: number
  real_precision: null
  real_recall: null
  confirmed_fraud_count: null
  limitations?: string[]
  interpretation: string
}

export type LabeledErpTable = 'accounting' | 'changes'
export type LabeledErpOutcome = 'tp' | 'fp' | 'fn' | 'tn'
export type LabeledErpVersion = 'v1' | 'v2'

export function labeledErpUrl(
  path: string,
  version: LabeledErpVersion,
  params: Record<string, string | number> = {},
): string {
  const query = new URLSearchParams(
    Object.entries({ ...params, version }).map(([key, value]) => [key, String(value)]),
  )
  return `/api/labeled-erp/${path}?${query}`
}

export function labeledErpEvidenceUrl(table: LabeledErpTable, rowId: string, version: LabeledErpVersion): string {
  return labeledErpUrl(`evidence/${table}/${encodeURIComponent(rowId)}`, version)
}

export interface LabeledErpMetric {
  precision: number | null
  recall: number | null
  f1: number | null
  average_precision: number | null
  tp: number
  fp: number
  fn: number
  tn: number
  threshold?: number
  records?: number
}

export interface LabeledErpPartitionSummary {
  rows: number
  positives: number
  templates: number[]
}

export interface LabeledErpDevelopmentFold {
  fold: string
  selected_model: string
  model_metrics: Record<string, LabeledErpMetric>
  partitions: {
    train: LabeledErpPartitionSummary
    validation: LabeledErpPartitionSummary
    test: LabeledErpPartitionSummary
  }
  per_template?: { template_id: number; rows: number; positives: number; detected: number; missed: number }[]
}

export interface LabeledErpGroupedDevelopment {
  pooled_metrics: LabeledErpMetric & { note: string }
  mean_fold_f1: number
  folds: LabeledErpDevelopmentFold[]
}

export interface LabeledErpTableReport {
  table: LabeledErpTable
  source_rows: number
  scope_rows: number
  selected_model: string
  model_metrics: Record<string, LabeledErpMetric>
  test_rows: number
  test_positives: number
  feature_overlap: {
    seen_test_rows: number
    seen_test_positive_rows: number
    novel_metrics: LabeledErpMetric
  }
  per_template: { template_id: number; rows: number; positives: number; detected: number; missed: number }[]
  baseline_primary?: {
    analysis_id: string
    selected_model: string
    metrics: LabeledErpMetric
  }
  grouped_development?: LabeledErpGroupedDevelopment
}

export interface LabeledErpReport {
  analysis_id: string
  version?: string
  active_version?: 'v1' | 'v2'
  study_status?: string
  dataset: {
    dataset: string
    repository: string
    commit: string
    origin: string
    license: string
    license_url: string
    files: Record<string, { path: string; url?: string; bytes: number; sha256: string }>
    published_split: string[] | null
    published_split_note: string
  }
  label_scope: string
  split: { train_templates: number[]; validation_templates: number[]; test_templates: number[] }
  splits?: Record<string, {
    train_templates: number[]
    validation_templates: number[]
    test_templates: number[]
  }>
  tables: LabeledErpTableReport[]
  real_company_precision: null
  real_company_recall: null
}

export interface LabeledErpExample {
  row_id: string
  template_id: number
  label: boolean
  predicted: boolean
  score: number
  outcome: LabeledErpOutcome
}

export interface LabeledErpExamples {
  items: LabeledErpExample[]
  total: number
  page: number
  page_size: number
}

export interface LabeledErpEvidence {
  analysis_id: string
  table: LabeledErpTable
  row_id: string
  raw_record: Record<string, unknown>
  features: Record<string, unknown>
  prediction: { model: string; score: number; threshold: number; predicted: boolean }
  truth: { label: boolean; label_name: string; process_label: boolean }
  scope: string
}

export interface LabeledErpDiagnosticErrorGroup {
  value: string
  error_rows: number
  false_positives: number
  false_negatives: number
}

export interface LabeledErpDiagnosticCategoryGroup {
  feature_group_id: string
  rows: number
  positive_rows: number
  negative_rows: number
  category_summary: Record<string, string | null>
}

export interface LabeledErpDiagnosticsTable {
  table: LabeledErpTable
  test_rows: number
  false_positive_rows: number
  false_negative_rows: number
  feature_equivalence: {
    classes_with_both_labels: number
    rows_in_conflicting_classes: number
    positive_rows_in_conflicts: number
    negative_rows_in_conflicts: number
    top_conflicting_groups: LabeledErpDiagnosticCategoryGroup[]
  }
  errors_by_template: {
    template_id: number
    test_rows: number
    positives: number
    false_positives: number
    false_negatives: number
  }[]
  errors_by_tcode: { available: boolean; groups: LabeledErpDiagnosticErrorGroup[] }
  errors_by_fname: { available: boolean; groups: LabeledErpDiagnosticErrorGroup[] }
}

export interface LabeledErpDiagnostics {
  parent_analysis_id: string
  scope_note?: string
  tables: LabeledErpDiagnosticsTable[]
}

export interface RealReviewSample {
  analysis_id: string
  total: number
  items: { case_id: string; purchase_document: string | number; process_category: string }[]
}

export interface BlindedEvidence {
  analysis_id: string
  dataset: Record<string, unknown>
  case_id: string
  purchase_document: string | number
  process_context: Record<string, unknown>
  flow_context: string
  event_trace: Record<string, unknown>[]
  timestamp_tie_groups: Record<string, unknown>[]
  temporal_order_note: string
  blinded_review: true
  labels_available: false
  limitations: string[]
}

export interface RealCandidate {
  case_id: string
  purchase_document: string | number
  vendor: string
  spend_area: string
  process_category: string
  finding_types: string[]
  control_codes: string[]
  control_count: number
  statistical_candidate: boolean
  priority: string | number
  isolation_forest_score: number | null
  isolation_forest_percentile: number | null
  fraud_confirmed: false
  legal_violation_confirmed: false
  review_status: string
}

export interface RealCandidatesPage {
  schema_version: string
  channel: string
  query: string
  page: number
  page_size: number
  total: number
  pages: number
  candidates: RealCandidate[]
}

export interface RealEvidence {
  case_id: string
  purchase_document: string | number
  process: string
  decision: string
  legal_violation_confirmed: false
  fraud_confirmed: false
  currency_note?: string
  evidence: Record<string, unknown>[]
  model_scores: Record<string, unknown>
  shap: Record<string, unknown>[]
  events: Record<string, unknown>[]
  system2_status: string
  limitations: string[]
  dataset: Record<string, unknown>
  case_context: Record<string, unknown>
  flow_guard: string
  event_trace: Record<string, unknown>[]
  timestamp_tie_groups: Record<string, unknown>[]
  temporal_order_note: string
  review_status: string
  labels_available: false
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function parse<T>(response: Response): Promise<T> {
  if (response.ok) return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
  let message = `İstek başarısız (${response.status}).`
  try {
    const body = await response.json()
    if (typeof body.detail === 'string') message = body.detail
  } catch {
    // The server did not send JSON; keep the generic message.
  }
  throw new ApiError(response.status, message)
}

export function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  return fetch(url, { signal }).then((response) => parse<T>(response))
}

export function entriesUrl(dataset: string, params: Record<string, string | number>): string {
  const query = new URLSearchParams(Object.entries(params).map(([key, value]) => [key, String(value)]))
  return `/api/datasets/${encodeURIComponent(dataset)}/entries?${query}`
}

export function exportUrl(dataset: string, params: { tier: string; review: string; q: string; sort: string }): string {
  const query = new URLSearchParams(params)
  return `/api/datasets/${encodeURIComponent(dataset)}/export.csv?${query}`
}

export function entryUrl(dataset: string, entryId: string, suffix = ''): string {
  return `/api/datasets/${encodeURIComponent(dataset)}/entries/${encodeURIComponent(entryId)}${suffix}`
}

export function saveReview(dataset: string, entryId: string, body: { verdict: Verdict; note: string; reviewer: string }) {
  return fetch(entryUrl(dataset, entryId, '/review'), {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).then((response) => parse<ReviewDetail>(response))
}

export function clearReview(dataset: string, entryId: string, reviewer: string) {
  const query = new URLSearchParams({ reviewer })
  return fetch(`${entryUrl(dataset, entryId, '/review')}?${query}`, { method: 'DELETE' }).then((response) => parse<void>(response))
}

export function uploadLedger(file: File, asOf: string) {
  const body = new FormData()
  body.append('file', file)
  body.append('as_of', asOf)
  return fetch('/api/uploads', { method: 'POST', body }).then((response) => parse<UploadResult>(response))
}

export function createUploadJob(file: File, asOf: string, companyId: string, historyScope: 'isolated' | 'published', historyFile?: File | null) {
  const body = new FormData()
  body.append('file', file)
  body.append('as_of', asOf)
  body.append('company_id', companyId)
  body.append('history_scope', historyScope)
  if (historyFile) body.append('history_file', historyFile)
  return fetch('/api/upload-jobs', { method: 'POST', body }).then((response) => parse<UploadJob>(response))
}

export function getUploadJob(id: string, signal?: AbortSignal) {
  return getJson<UploadJob>(`/api/upload-jobs/${encodeURIComponent(id)}`, signal)
}
