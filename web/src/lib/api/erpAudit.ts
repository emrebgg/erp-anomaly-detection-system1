import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export const ERP_BASE = '/api/erp-audit'

export type AuditType =
  | 'duplicate_invoice'
  | 'overpayment'
  | 'payment_before_acceptance'
  | 'split_purchase'
  | 'limit_22d'
  | 'missing_documents'
  | 'research_before_approval'

export interface Rates {
  tp: number
  fp: number
  fn: number
  precision: number | null
  recall: number | null
  f1?: number
}

export interface AuditAlert {
  id: string
  type: AuditType
  title: string
  date: string
  supplier_id: string
  risk_amount: number
  currency: string
  confirmed_by: 'engine' | 'model' | 'rule' | null
  method: 'rule' | 'exact_number' | 'exact_number_cross_year' | 'near_duplicate_model'
  probability: number | null
  records: string[]
  legal_ready: boolean
  sources: string[]
  explanation: 'llm_draft' | 'rejected' | 'abstained' | 'provider_unavailable' | null
  /** Supplementary text-audit warnings on an accepted draft (0 when none or no draft). */
  text_warnings?: number
  lint: number
  triage: TriageEntry | null
}

export type TriageStatus = 'reviewed' | 'false_alarm' | 'escalated'

export interface TriageEntry {
  status: TriageStatus
  note: string
  updated: string
}

/** A candidate the rule engine did not confirm: listed with the reason instead of dropped. */
export interface HeldItem {
  id: string
  type: AuditType
  title: string
  invoices: string[]
  orders: string[]
  supplier_id: string
  date: string
  risk_amount: number
  currency: string
  engine_status: string
  reason: string
}

export interface AuditRun {
  id: string
  state: 'running' | 'done' | 'failed'
  progress: [number, number]
  error: string | null
  seconds: number | null
  source: { kind: 'sample'; seed: number } | { kind: 'upload'; name: string }
  ledger: {
    /** Content digest of the ledger; null while the scan is starting. */
    key?: string | null
    context: Record<string, string>
    receipts_complete: boolean
    payments_complete: boolean
    labelled: boolean
    orders: number
    invoices: number
    receipts: number
    payments: number
  }
  candidates?: number
  alerts?: AuditAlert[]
  by_type?: Record<AuditType, { title: string; alerts: number; risk_amount: number | null }>
  currency?: string | null
  currencies?: string[]
  confirmed_by?: { engine: number; model: number; rule?: number }
  held?: Record<string, number>
  held_by_type?: Partial<Record<AuditType, number>>
  held_items?: HeldItem[]
  score?: { per_type: Record<AuditType, Rates>; overall: Rates }
  triage?: { enabled: boolean; counts: Record<'open' | TriageStatus, number> }
  signals?: ReviewSignals | null
}

export type SignalType =
  | 'invoice_before_order'
  | 'payment_without_order'
  | 'shared_bank_reference'
  | 'near_limit_cluster'
  | 'supplier_concentration'
  | 'ghost_supplier'
  | 'sod_order_receipt'
  | 'sod_invoice_payment'
  | 'price_change_after_receipt'
export interface ControlSourceExcerpt {
  id: string
  text: string
  document_url?: string
  document_sha256?: string
  page?: number
}
export interface ControlSourceRef {
  source_id: string
  title: string
  instrument: string
  temporal_status: 'in_force_no_repeal_found' | 'not_in_force_on_date' | (string & {})
  temporal_basis?: string
  excerpts: ControlSourceExcerpt[]
  eligibility?: string
  sources_sha256?: string
}
export interface ReviewSignal {
  id: string
  type: SignalType
  title: string
  date: string
  supplier_id: string
  amount: number
  currency: string
  invoices: string[]
  orders: string[]
  payments: string[]
  detail: Record<string, string | number | boolean | null | number[] | string[]>
  engine: {
    status: string
    control: string | null
    observation: string | null
    missing_information: string[] | null
    note: string | null
    sources?: ControlSourceRef[]
  }
  sources: string[]
}
export interface ReviewSignals {
  version: string
  by_type: Partial<Record<SignalType, number>>
  types: Partial<Record<SignalType, string>>
  items: ReviewSignal[]
  score: Partial<Record<SignalType, { tp: number; fp: number; fn: number; overlap_existing_labels?: number }>> | null
}

export interface LegalSource {
  source_id: string
  law: string
  article: string
  title: string
  url: string
  mapping_limit: string
  version_id: string
  finding_connection: string
  transaction_dates: string[]
  excerpts: { id: string; text: string }[]
  resolutions: { date: string; status: string; effective_from: string | null; effective_to: string | null; verified_through: string | null }[]
}

export interface Fact {
  id: string
  label: string
  value: string
  evidence_ids: string[]
}

export interface Explanation {
  status: 'llm_draft' | 'rejected' | 'abstained' | 'provider_unavailable'
  failure_code: string | null
  generated_at: string
  model_identity: { model: string; model_digest: string } | null
  output: {
    case_summary: string
    connections: { explanation: string; fact_ids: string[]; source_ids: string[] }[]
    question_ids: string[]
  } | null
  raw_reply: string | null
  packet_sha256: string
  text_audit?: { version: string; warnings: TextWarning[] } | null
  lint?: LintWarning[]
  prompt?: string
}

export interface TextWarning {
  code: 'role' | 'verdict' | 'unhedged' | 'number' | 'citation'
  field: string
  excerpt: string
  message: string
}

export interface LintWarning {
  code: 'supplier_called_buyer' | 'buyer_called_supplier' | 'unhedged_severe_claim' | 'unknown_record'
  where: string
  message: string
  id?: string
  word?: string
}

export interface AuditFindingCriterion {
  source_id: string
  law: string
  article: string
  title: string
  version_id: string
  transaction_dates: string[]
}

export interface AuditFinding {
  type: AuditType
  title: string
  condition: string
  facts: string[]
  records: string[]
  criteria: AuditFindingCriterion[]
  criteria_note: string | null
  effect: { label: string; amount: number; currency: string }
  cause: string
  recommendation: string
  rationale_status: string
  legal_verdict: false
}

export interface AlertDetail {
  alert: Omit<AuditAlert, 'records' | 'legal_ready' | 'sources' | 'explanation' | 'confirmed_by'> & {
    invoices: string[]
    orders: string[]
    payment: string | null
  }
  finding: {
    id: string
    control: string
    title: string
    status: string
    observation: string
    missing_information: string[]
    alternative_explanations: string[]
    model: { kind: string; probability: number } | null
    origin: 'engine' | 'model_candidate' | 'rule_candidate'
  }
  facts: Fact[]
  records: { id: string; table: 'orders' | 'invoices' | 'receipts' | 'payments'; record: Record<string, unknown> }[]
  legal: {
    sources: LegalSource[]
    abstention_reason: string | null
    rejected: { source_id: string; reason: string }[]
    operation: string
    questions: { id: string; text: string }[]
    analysis_sha256: string
    packet_sha256: string
  }
  explanation: Explanation | null
  triage: TriageEntry | null
  audit_finding?: AuditFinding
}

export interface RealDuplicateRun {
  dataset: string
  protocol: string
  seeds: number[]
  invoices: number
  injected: number
  tp: number
  fn: number
  recall: number
  recall_ci95: [number, number] | null
  precision_injection: number
  new_false_alerts: number
  natural_alerts_unlabelled: number
  exact_rule_recall: number
  sample: { seed: number; n: number; population: number; by_method: Record<string, Record<string, number>>; false_alarm_share: number }
}

export interface MatcherV2Side {
  injected: number
  tp: number
  recall: number
  recall_ci95: [number, number] | null
  new_false_alerts: number
  precision_injection: number
  natural_alerts: number
  natural_model_alerts: number
  natural_by_relation: Record<string, number>
  refund_share: number
}

export interface MatcherV2Run {
  source: 'fulton' | 'montgomery'
  dataset: string
  protocol: string
  seeds: number[]
  invoices: number
  gate_on: MatcherV2Side
  gate_off: MatcherV2Side
  model_alert_reduction: number
  sample: {
    seed: number
    n: number
    categories: Record<string, number>
    false_alarm_share: number
    false_alarm_ci95: [number, number] | null
    model_by_relation: Record<string, number>
    reviewer: string
  }
}

export interface MatcherV3Side {
  recall: number | null
  natural_model_alerts: number
  model_alerts_per_1000_invoices: number
  sample_n: number
  likely_duplicate_share: number
  likely_duplicate_ci95: [number, number] | null
}

export interface MatcherV3Run {
  source: 'college_station' | 'fulton' | 'montgomery'
  dataset: string
  invoices: number
  seeds: number[]
  sample_seed: number
  v2: MatcherV3Side
  v3: MatcherV3Side
}

export interface RealDataRun {
  version: string
  dataset: string
  protocol: string
  seeds: number[]
  orders: number
  invoices: number
  per_type: Partial<
    Record<
      'overpayment' | 'payment_before_acceptance',
      { injected: number; tp: number; fn: number; recall: number; recall_ci95: [number, number] | null; new_false_alerts: number; natural_alerts_unlabelled: number }
    >
  >
  unrecorded_invoice_clearings: number
  sample: { seed: number; n: number; population: number; by_type: Record<string, Record<string, number>>; reviewer: string }
}

export interface Benchmark {
  seeds: number[]
  per_type: Partial<Record<AuditType, Rates>>
  overall: Rates
  duplicate_exact_rule_only: Rates
  split_engine_heuristic_only: Rates
  seconds: number
  ledgers: { seed: number; invoices: number; payments: number; orders: number; receipts: number; alerts: number; seconds: number }[]
  matcher: { threshold: number; train_seeds: number[]; oof: Rates & { pairs: number; positive_pairs: number }; oof_exact_rule_only: Rates }
  post_test_change: {
    changed: string[]
    first_run_overall: Rates
    first_run_duplicate_invoice: Rates
    v2_overall: Rates
    v2_duplicate_invoice: Rates
  }
  fresh: {
    seeds: number[]
    per_type: Partial<Record<AuditType, Rates>>
    overall: Rates
    duplicate_exact_rule_only: Rates
    frozen_commit: string | null
    generated_at: string
    protocol: string
    invoices: number
    version: string
  } | null
  fresh_runs?: NonNullable<Benchmark['fresh']>[]
  /** Real BPI 2019 SAP log with known payments injected into the real background; newest first. */
  real_data_runs?: RealDataRun[]
  /** Duplicate invoices on the real Fulton County payment ledger. */
  real_duplicate_run?: RealDuplicateRun | null
  matcher_v2_runs?: MatcherV2Run[]
  matcher_v3_runs?: MatcherV3Run[]
  llm: {
    attempts: number
    accepted: number
    models: string[]
    seeds: number[]
    per_group: number
    groups: Record<string, { attempts: number; accepted: number; failures: Record<string, number> }>
    lint?: { drafts_with_warnings: number; codes: Record<string, number> } | null
  } | null
  llm_runs?: NonNullable<Benchmark['llm']>[]
  prompt_comparison?: PromptComparison | null
  prompt_comparisons?: PromptComparison[]
}

const key = {
  latest: ['erp-audit', 'latest'] as const,
  run: (id: string) => ['erp-audit', 'run', id] as const,
  alert: (rid: string, aid: string) => ['erp-audit', 'alert', rid, aid] as const,
}

export const useAuditBenchmark = () =>
  useQuery({
    queryKey: ['erp-audit', 'benchmark'],
    queryFn: ({ signal }) => api.get<Benchmark>(`${ERP_BASE}/benchmark`, { signal }),
    staleTime: Infinity,
  })

export const useLatestAudit = () =>
  useQuery({
    queryKey: key.latest,
    queryFn: ({ signal }) => api.get<{ run: AuditRun | null }>(`${ERP_BASE}/runs/latest`, { signal }),
    staleTime: 0,
  })

export const useAuditRun = (id: string | null) =>
  useQuery({
    queryKey: key.run(id ?? ''),
    queryFn: ({ signal }) => api.get<AuditRun>(`${ERP_BASE}/runs/${id}`, { signal }),
    enabled: !!id,
    // A finished run never changes: do not refetch it on window focus, where a
    // briefly unreachable server would put an error over a valid result.
    staleTime: (q) => (q.state.data && q.state.data.state !== 'running' ? Infinity : 0),
    // Stop polling on an error too (e.g. the server restarted and forgot the run).
    refetchInterval: (q) => (q.state.status !== 'error' && q.state.data?.state === 'running' ? 300 : false),
    retry: false,
  })

export function useStartAudit(onStarted: (run: AuditRun) => void) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (input: { seed: number; file?: File }) =>
      input.file
        ? api.upload<AuditRun>(`${ERP_BASE}/runs/upload`, input.file)
        : api.post<AuditRun>(`${ERP_BASE}/runs/sample`, { seed: input.seed }),
    onSuccess: (run) => {
      client.setQueryData(key.run(run.id), run)
      client.setQueryData(key.latest, { run })
      onStarted(run)
    },
  })
}


export const useAlertDetail = (rid: string | null, aid: string | null) =>
  useQuery({
    queryKey: key.alert(rid ?? '', aid ?? ''),
    queryFn: ({ signal }) => api.get<AlertDetail>(`${ERP_BASE}/runs/${rid}/alerts/${aid}`, { signal }),
    enabled: !!rid && !!aid,
    staleTime: 60_000,
  })

export function useExplainAlert(rid: string | null, aid: string | null) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<Explanation>(`${ERP_BASE}/runs/${rid}/alerts/${aid}/explain`, {}),
    onSuccess: (explanation) => {
      client.setQueryData<AlertDetail>(key.alert(rid ?? '', aid ?? ''), (old) => (old ? { ...old, explanation } : old))
      client.invalidateQueries({ queryKey: key.run(rid ?? '') })
    },
  })
}

export function useTriageAlert(rid: string | null, aid: string | null) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { status: TriageStatus | null; note: string }) =>
      api.patch<{ triage: TriageEntry | null }>(`${ERP_BASE}/runs/${rid}/alerts/${aid}/triage`, body),
    onSuccess: ({ triage }) => {
      client.setQueryData<AlertDetail>(key.alert(rid ?? '', aid ?? ''), (old) => (old ? { ...old, triage } : old))
      client.invalidateQueries({ queryKey: key.run(rid ?? '') })
    },
  })
}

export interface TriageImportPreview {
  new: number
  existing: number
  conflicts: number
  total: number
  ledgers: number
}

export function useTriageImport() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ file, apply }: { file: File; apply: boolean }) =>
      api.upload<{ preview?: TriageImportPreview; result?: { added: number; skipped_same: number; kept_existing: number; overwritten: number } }>(
        `${ERP_BASE}/triage/import${apply ? '?apply=true' : ''}`,
        file,
      ),
    onSuccess: (_, { apply }) => {
      if (apply) client.invalidateQueries({ queryKey: ['erp-audit'] })
    },
  })
}

export interface PromptComparison {
  runs: {
    prompt: string
    seeds: number[]
    attempts: number
    accepted: number
    role_warnings: number
    other_warnings: number
    prose_text?: number
    provider_failures?: number
  }[]
  criteria_met: boolean
  protocol: string
  lint_rule: 'window' | 'fixed'
  confounded?: boolean
}
