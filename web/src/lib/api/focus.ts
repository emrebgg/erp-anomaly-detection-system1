import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export type Tier = 'high' | 'review' | 'none'

export interface Confusion {
  tp: number
  fp: number
  fn: number
  tn: number
  precision: number
  recall: number
  f1: number
  flagged: number
  flag_rate: number
}

export interface Baseline extends Confusion {
  oof_average_precision: number
  test_average_precision: number
  test_roc_auc: number
}

export interface ArmSummary {
  accepted: number
  accepted_rate: number
  issues: Record<string, number>
  drafts_with_issue: Record<string, number>
  median_seconds: number | null
  claims_total?: number
  claims_supported?: number
  claim_support_rate?: number
  repaired?: number
}

export interface JustificationReport {
  model: string
  cases: number
  free: ArmSummary
  grounded: ArmSummary
  verified: ArmSummary
  by_tier: Record<string, { cases: number; free: number; grounded: number; verified: number }>
}

export interface FocusSummary {
  created_at: string
  source: {
    name: string
    url: string
    citation: string
    label_meaning: string
    limits: string[]
    transactions: number
    frauds: number
    sha256: string
  }
  protocol: {
    development: { transactions: number; frauds: number }
    test: { transactions: number; frauds: number }
    oof_frauds: number
    feature_count: number
    test_labels_used_for_selection: boolean
    selection_disclosure?: Record<string, string>
    ensemble: string
  }
  thresholds: Record<'high' | 'review', { log_odds: number; probability: number }>
  test: {
    average_precision: number
    roc_auc: number
    high: Confusion
    review: Confusion
    bootstrap_95: {
      resampling?: string
      average_precision: [number, number]
      high: Record<'precision' | 'recall' | 'f1', [number, number]>
      review: Record<'precision' | 'recall' | 'f1', [number, number]>
    }
    without_development_duplicates: { excluded_rows: number; excluded_frauds: number }
  }
  oof: { average_precision: number; high: Confusion; review: Confusion }
  baselines: Record<string, Baseline>
  alternatives: Record<string, { note: string; test: Confusion }>
  justification: JustificationReport[]
}

export interface FocusCase {
  tx_id: number
  case_id: string
  tier: Tier
  probability: number
  amount: number
  seconds_from_start: number
  label: 0 | 1
  explained: boolean
}

export interface Factor {
  id: string
  feature: string
  label: string
  value: number
  value_text: string
  contribution: number
  direction: 'increases' | 'decreases'
  legit_percentile: number | null
  comparison: string
  anonymous: boolean
}

export interface EvidencePack {
  case_id: string
  tx_id: number
  decision: {
    id: 'E0'
    tier: Tier
    probability: number
    probability_text: string
    threshold_high_text: string
    threshold_review_text: string
    threshold_high: number
    threshold_review: number
    log_odds: number
    bias: number
    text: string
  }
  factors: Factor[]
  other_contribution: number
  amount: { id: 'E1'; value: number; value_text: string; comparison: string; legit_median_text: string; fraud_median_text: string }
  neighbours: {
    id: 'E2'
    k: number
    fraud_neighbours: number
    fraud_share: number
    nearest_known_frauds: { tx_id: number; distance: number }[]
    development_fraud_rate: number
    text: string
  }
  time: { seconds_from_start: number; hour: number }
  limits: string[]
}

export interface Claim {
  kanit: string
  etki: 'riski_artiriyor' | 'riski_azaltiyor' | 'baglam'
  aciklama: string
}

export interface Draft {
  ozet: string
  gerekceler: Claim[]
  alternatif_aciklama: string
  onerilen_kontroller: string
}

export interface Issue {
  code: string
  where: string
  detail: string
}

export interface Check {
  accepted: boolean
  issues: Issue[]
  claims_total?: number
  claims_supported?: number
}

export interface Receipt {
  case_id: string
  model: string
  executed_at: string
  state: 'accepted' | 'failed'
  repaired?: boolean
  draft?: Draft
  check?: Check
  attempts: { draft?: Draft | null; check?: Check; error?: string; elapsed_seconds?: number }[]
  elapsed_seconds: number
}

export interface CaseDetail {
  pack: EvidencePack
  /** Bank label for evaluation only; null when an uploaded file has no labels. */
  label: 0 | 1 | null
  explanation: Receipt | null
}

export const FOCUS_BASE = '/api/focus'

const key = {
  summary: ['focus', 'summary'] as const,
  cases: ['focus', 'cases'] as const,
  case: (id: string, base: string) => ['focus', 'case', base, id] as const,
}

export const useFocusSummary = () =>
  useQuery({ queryKey: key.summary, queryFn: ({ signal }) => api.get<FocusSummary>('/api/focus/summary', { signal }), staleTime: Infinity })

export const useFocusCases = () =>
  useQuery({
    queryKey: key.cases,
    queryFn: ({ signal }) => api.get<{ cases: FocusCase[]; test_transactions: number }>('/api/focus/cases', { signal }),
    staleTime: 60_000,
  })

/** ``base`` is ``/api/focus`` for the locked test or ``/api/focus/stream/<id>`` for a live stream. */
export const useFocusCase = (id: string | null, base: string = FOCUS_BASE) =>
  useQuery({
    queryKey: key.case(id ?? '', base),
    queryFn: ({ signal }) => api.get<CaseDetail>(`${base}/cases/${id}`, { signal }),
    enabled: !!id,
    staleTime: 60_000,
  })

export function useExplain(id: string | null, base: string = FOCUS_BASE) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<Receipt>(`${base}/cases/${id}/explain`, {}),
    onSuccess: (receipt) => {
      client.setQueryData<CaseDetail>(key.case(id ?? '', base), (old) => (old ? { ...old, explanation: receipt } : old))
      client.invalidateQueries({ queryKey: key.cases })
    },
  })
}

/* ------------------------------------------------------------ live stream */

export type StreamState = 'starting' | 'running' | 'done' | 'stopped' | 'failed'

export interface StreamRates {
  tp: number
  fp: number
  fn: number
  tn: number
  flagged: number
  precision: number | null
  recall: number | null
  f1: number | null
}

export interface StreamAlert {
  seq: number
  case_id: string
  tx_id: number
  tier: Exclude<Tier, 'none'>
  probability: number
  amount: number
  seconds: number
  label: 0 | 1 | null
  seen_in_training: boolean
  processed_at: number
}

export interface StreamMissed {
  case_id: string
  tx_id: number
  probability: number
  amount: number
  seconds: number
}

export interface StreamSummary {
  transactions: number
  alerts: number
  ms_per_transaction: number
  tiers: Record<'high' | 'review', StreamRates>
  average_precision?: number
  roc_auc?: number
  locked_test_check?: { equal: boolean; max_abs_log_odds_difference: number; tier_mismatches: number }
}

export interface StreamStatus {
  id: string
  state: StreamState
  error: string | null
  source: string
  kind: 'replay' | 'upload'
  labelled: boolean
  speed: number
  processed: number
  total: number
  history_rows: number
  excluded_training_rows: number
  first_time: number | null
  clock: number | null
  span_seconds: number
  ms_per_transaction: number
  alerts_total: number
  alerts: StreamAlert[]
  tiers: Record<'high' | 'review', StreamRates>
  frauds_seen: number
  missed: StreamMissed[]
  summary: StreamSummary | null
}

export interface StreamRun {
  session: string
  source: string
  kind: 'replay' | 'upload'
  labelled: boolean
  speed: number
  started_at: string
  finished_at: string
  summary: StreamSummary
  excluded_training_rows: number
}

export const streamBase = (id: string) => `/api/focus/stream/${id}`
const live = (s?: StreamState) => s === 'starting' || s === 'running'

export const useStreamLatest = () =>
  useQuery({
    queryKey: ['focus', 'stream', 'latest'],
    queryFn: ({ signal }) => api.get<{ live: Omit<StreamStatus, 'alerts'> | null; runs: StreamRun[] }>('/api/focus/stream/latest', { signal }),
    staleTime: 5_000,
  })

export const useStream = (id: string | null) =>
  useQuery({
    queryKey: ['focus', 'stream', id],
    queryFn: ({ signal }) => api.get<StreamStatus>(streamBase(id ?? ''), { signal }),
    enabled: !!id,
    refetchInterval: (q) => (live(q.state.data?.state) ? 400 : false),
    retry: false,
  })

export function useStartStream(onStarted: (s: StreamStatus) => void) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (input: { speed: number; file?: File }) =>
      input.file
        ? api.upload<StreamStatus>('/api/focus/stream/upload', input.file, { query: { speed: input.speed } })
        : api.post<StreamStatus>('/api/focus/stream/replay', { speed: input.speed }),
    onSuccess: (status) => {
      client.setQueryData(['focus', 'stream', status.id], status)
      onStarted(status)
    },
  })
}

export function useStopStream(id: string | null) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<StreamStatus>(`${streamBase(id ?? '')}/stop`, {}),
    onSuccess: () => client.invalidateQueries({ queryKey: ['focus', 'stream'] }),
  })
}
