export type StudyCounts = {
  checks: number; passed: number; true_positive: number; false_positive: number; false_negative: number
  precision: number | null; recall: number | null; abstained: number; decisive_coverage: number | null
  confusion: Record<string, Record<string, number>>
}
export type ProcurementStudy = {
  version: 'procurement_study_v1'; kind: 'developer_synthetic_stress'; synthetic: true
  expert_validated: false; independent_holdout: false; real_hospital_performance: false; legal_accuracy: null
  generated_at: string; engine_sha256: string; registry_sha256: string; cases: number; groups: number
  archived?: boolean; current_compatible?: boolean
  operational: StudyCounts; families: (StudyCounts & { id: string; title: string })[]
  source_policy: { checks: number; passed: number }; invariance: { checks: number; passed: number; scope: string }
  performance: { median_ms: number; p95_ms: number; snapshot_reused_within_batch: true; http_requests_reverify_sources: true }
  llm: {
    executed: boolean; model: string; selected_cases: number; attempts: number; accepted: number; fallback: number
    not_called: number; failures: Record<string, number>; model_digests: string[]; expert_scored: false; selection_policy: string
    latency: { median_seconds: number | null; max_seconds: number | null }
  }
}

const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const count = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0
const ratio = (v: unknown) => v === null || finite(v) && v <= 1
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const counts = (v: unknown) => object(v) && count(v.checks) && count(v.passed) && v.passed <= v.checks
const statuses = ['review_candidate', 'no_signal', 'insufficient_evidence']
function metrics(v: unknown): v is StudyCounts {
  if (!counts(v) || !object(v) || !count(v.true_positive) || !count(v.false_positive) || !count(v.false_negative)
    || !count(v.abstained) || !count(v.checks) || v.abstained > v.checks || !ratio(v.precision) || !ratio(v.recall)
    || !ratio(v.decisive_coverage) || !object(v.confusion)) return false
  const matrix = v.confusion
  if (!statuses.every(a => object(matrix[a]) && statuses.every(b => count((matrix[a] as Record<string, unknown>)[b])))) return false
  const c = matrix as Record<string, Record<string, number>>
  return statuses.reduce((n, a) => n + statuses.reduce((s, b) => s+c[a][b], 0), 0) === v.checks
    && statuses.reduce((n, s) => n+c[s][s], 0) === v.passed
    && statuses.reduce((n, s) => n+c[s].insufficient_evidence, 0) === v.abstained
    && c.review_candidate.review_candidate === v.true_positive
    && c.no_signal.review_candidate+c.insufficient_evidence.review_candidate === v.false_positive
    && c.review_candidate.no_signal+c.review_candidate.insufficient_evidence === v.false_negative
}

export function isProcurementStudy(v: unknown): v is ProcurementStudy {
  if (!object(v) || v.version !== 'procurement_study_v1' || v.kind !== 'developer_synthetic_stress' || v.synthetic !== true
    || v.expert_validated !== false || v.independent_holdout !== false || v.real_hospital_performance !== false || v.legal_accuracy !== null
    || typeof v.generated_at !== 'string' || !Number.isFinite(Date.parse(v.generated_at)) || !hash(v.engine_sha256) || !hash(v.registry_sha256)
    || !count(v.cases) || v.cases < 1 || !count(v.groups) || v.groups < 1 || v.groups > v.cases || !metrics(v.operational)
    || v.operational.checks !== v.cases || !counts(v.source_policy) || !counts(v.invariance)
    || !Array.isArray(v.families) || v.families.length !== 10) return false
  const ids = new Set<string>()
  if (!v.families.every(f => object(f) && typeof f.id === 'string' && !ids.has(f.id) && !!ids.add(f.id)
    && typeof f.title === 'string' && metrics(f))) return false
  if (v.families.reduce((n, f) => n+f.checks, 0) !== v.cases || v.families.reduce((n, f) => n+f.passed, 0) !== v.operational.passed) return false
  const p = v.performance, l = v.llm
  if (!object(p) || !finite(p.median_ms) || !finite(p.p95_ms) || p.p95_ms < p.median_ms
    || p.snapshot_reused_within_batch !== true || p.http_requests_reverify_sources !== true
    || !object(l) || typeof l.executed !== 'boolean' || typeof l.model !== 'string' || !count(l.selected_cases)
    || !count(l.attempts) || !count(l.accepted) || !count(l.fallback) || !count(l.not_called)
    || l.attempts > l.selected_cases || l.accepted > l.attempts || l.fallback > l.selected_cases || l.not_called > l.selected_cases
    || l.expert_scored !== false || !object(l.failures) || !Object.values(l.failures).every(count)
    || !Array.isArray(l.model_digests) || !l.model_digests.every(hash) || !object(l.latency)) return false
  if (l.executed && l.attempts+l.not_called !== l.selected_cases) return false
  return (l.latency.median_seconds === null || finite(l.latency.median_seconds))
    && (l.latency.max_seconds === null || finite(l.latency.max_seconds))
}
