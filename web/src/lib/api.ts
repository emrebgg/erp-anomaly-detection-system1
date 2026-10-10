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

export interface EntryDetail extends EntryRow {
  dataset: string
  audit_as_of: string
  thresholds: Partial<Record<Exclude<TierKey, 'none'>, number>>
  lines: Line[]
  linked: LinkedEntry[]
  components: { detector: string; name: string; score: number | null }[]
  indicators: { key: string; name: string; value: number | null }[]
  explanation: { kind: 'model' | 'control'; note: string; items: ExplanationItem[] }
  review_detail: ReviewDetail | null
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
  indistinguishable: boolean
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
  ceiling: {
    positives: number
    indistinguishable: number
    best_possible_true_positive: number
    structure: Record<string, number>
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

export function clearReview(dataset: string, entryId: string) {
  return fetch(entryUrl(dataset, entryId, '/review'), { method: 'DELETE' }).then((response) => parse<void>(response))
}

export function uploadLedger(file: File, asOf: string) {
  const body = new FormData()
  body.append('file', file)
  body.append('as_of', asOf)
  return fetch('/api/uploads', { method: 'POST', body }).then((response) => parse<UploadResult>(response))
}
