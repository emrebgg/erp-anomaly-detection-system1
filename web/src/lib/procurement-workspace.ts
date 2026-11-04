import { PROCUREMENT_VERSION } from '@/lib/procurement-legal'

export const MODEL_NAMES: Record<string, string> = { normal: 'Normal / geçerli istisna', invoice_repeat: 'Fatura tekrarı', payment_validity: 'Ödeme geçerliliği ve tekrarı', payment_balance: 'Fatura–ödeme bakiyesi', account_matching: 'Satıcı hesabı ve ödeme eşleşmesi', outside: 'Diğer anomali', insufficient_evidence: 'Kanıt yetersiz' }
export const SOURCE_NAMES = { synb2b: 'SynB2B', finrca: 'FinRCA' }
export type ModelSource = keyof typeof SOURCE_NAMES
export type ModelView = 'all' | 'alarms' | 'without_alarm'
export type ModelData = { id: ModelSource; name: string; synthetic: true; legal_labels_available: false; availability: 'report_verified' | 'unavailable'; browsable: boolean; records: number | null; test_groups: number | null; unit: string; scope: string; limitation: string; report_sha256: string | null }
export type Experiment = { version: string; availability: 'verified' | 'unavailable'; synthetic: true; promoted: false; legal_validation: false; real_company_validated: false; acceptance_met?: boolean; report_sha256: string | null; results: { source: ModelSource; profile: string; records: number; test_groups: number; precision: number | null; recall: number | null; average_precision: number | null }[] }
export type Workspace = { version: string; automatic_violation_decision: false; model_results: Experiment[]; datasets: { version: string; turkish_legal_gold_standard_available: false; model_sources: ModelData[]; sources: { id: string; availability: string; counts: { purchase_documents: number; cases: number; events: number } | null; legal_labels_available: false }[] }; legal: { availability: string; documents: number | null; excerpts: number | null; developer_scenarios: number | null; expert_legal_validation: false } }
export type ModelFilters = { source: ModelSource; view: ModelView; family: string; query: string; cohort: string; page: number; limit: number }
export type ModelPage = ModelFilters & { version: string; synthetic: true; legal_labels_available: false; source_records: number; selected_profile: string; display_seed: 11; prediction_lock_sha256: string; total: number; pages: number; cohorts: string[]; rows: { cohort: string; case_id: string; score: number; predicted_class: string; alarm: boolean }[] }

const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const count = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
const probability = (v: unknown) => v === null || (typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 1)
const source = (v: unknown) => typeof v === 'string' && Object.hasOwn(SOURCE_NAMES, v)
const versions = ['payables_model_v1', 'payables_model_v2', 'payables_model_v3']

export function isModelData(v: unknown): v is ModelData {
  return object(v) && source(v.id) && typeof v.name === 'string' && v.synthetic === true && v.legal_labels_available === false
    && typeof v.browsable === 'boolean' && typeof v.unit === 'string' && typeof v.scope === 'string' && typeof v.limitation === 'string'
    && (v.availability === 'report_verified' ? count(v.records) && v.records > 0 && count(v.test_groups) && v.test_groups > 0 && hash(v.report_sha256)
      : v.availability === 'unavailable' && v.records === null && v.test_groups === null && v.report_sha256 === null && v.browsable === false)
}

export function isWorkspace(v: unknown): v is Workspace {
  if (!object(v) || v.version !== PROCUREMENT_VERSION || v.automatic_violation_decision !== false || !object(v.datasets)
    || v.datasets.version !== PROCUREMENT_VERSION || v.datasets.turkish_legal_gold_standard_available !== false
    || !Array.isArray(v.datasets.model_sources) || v.datasets.model_sources.length !== 2 || !v.datasets.model_sources.every(isModelData)
    || new Set(v.datasets.model_sources.map(s => s.id)).size !== 2 || !Array.isArray(v.datasets.sources)
    || !v.datasets.sources.every(s => object(s) && typeof s.id === 'string' && typeof s.availability === 'string' && s.legal_labels_available === false
      && (s.counts === null || (object(s.counts) && count(s.counts.cases) && count(s.counts.events) && count(s.counts.purchase_documents))))
    || !object(v.legal) || v.legal.expert_legal_validation !== false || !['verified', 'unavailable'].includes(String(v.legal.availability))
    || ![v.legal.documents, v.legal.excerpts, v.legal.developer_scenarios].every(n => n === null || count(n))
    || !Array.isArray(v.model_results) || v.model_results.length !== 3) return false
  const reports = v.model_results
  if (new Set(reports.map(r => object(r) ? r.version : '')).size !== 3) return false
  const validReports = reports.every(r => object(r) && versions.includes(String(r.version)) && r.synthetic === true && r.promoted === false
    && r.legal_validation === false && r.real_company_validated === false && Array.isArray(r.results)
    && (r.availability === 'unavailable' ? r.report_sha256 === null && r.results.length === 0
      : r.availability === 'verified' && hash(r.report_sha256) && typeof r.acceptance_met === 'boolean'
      && r.results.length === 2 && new Set(r.results.map(m => object(m) ? m.source : '')).size === 2
      && r.results.every(m => object(m) && source(m.source) && typeof m.profile === 'string' && count(m.records) && m.records > 0
        && count(m.test_groups) && m.test_groups > 0 && [m.precision, m.recall, m.average_precision].every(probability))))
  if (!validReports) return false
  const current = (reports as Experiment[]).find(r => r.version === 'payables_model_v3')!
  return v.datasets.model_sources.every(s => {
    const row = current.results.find(r => r.source === s.id)
    return row ? s.availability === 'report_verified' && s.records === row.records && s.test_groups === row.test_groups && s.report_sha256 === current.report_sha256
      : s.availability === 'unavailable'
  })
}

export function isModelPage(v: unknown, expected: ModelFilters): v is ModelPage {
  if (!object(v) || v.version !== PROCUREMENT_VERSION || v.synthetic !== true || v.legal_labels_available !== false
    || v.display_seed !== 11 || !hash(v.prediction_lock_sha256) || !Object.entries(expected).every(([k, value]) => v[k] === value)
    || typeof v.selected_profile !== 'string' || !count(v.source_records) || !count(v.total) || v.total > v.source_records
    || !count(v.pages) || v.pages !== Math.max(1, Math.ceil(v.total / expected.limit)) || expected.page > v.pages
    || !Array.isArray(v.cohorts) || !v.cohorts.length || !v.cohorts.every(c => typeof c === 'string' && new RegExp(`^${expected.source}_[0-9]+$`).test(c))
    || new Set(v.cohorts).size !== v.cohorts.length || (expected.cohort !== '' && !v.cohorts.includes(expected.cohort))
    || !Array.isArray(v.rows) || v.rows.length !== Math.min(expected.limit, v.total - (expected.page-1)*expected.limit)) return false
  const cohorts = new Set(v.cohorts)
  const ids = new Set<string>()
  return v.rows.every(r => {
    if (!object(r) || !cohorts.has(r.cohort) || typeof r.case_id !== 'string' || !r.case_id.length || r.case_id.length > 120
      || !Object.keys(r).every(k => ['cohort', 'case_id', 'score', 'predicted_class', 'alarm'].includes(k))
      || typeof r.score !== 'number' || !probability(r.score) || typeof r.predicted_class !== 'string' || !Object.hasOwn(MODEL_NAMES, r.predicted_class)
      || typeof r.alarm !== 'boolean' || (expected.view !== 'all' && r.alarm !== (expected.view === 'alarms'))
      || (expected.family !== 'all' && r.predicted_class !== expected.family) || (expected.cohort !== '' && r.cohort !== expected.cohort)
      || (expected.query !== '' && !r.case_id.toLowerCase().includes(expected.query.toLowerCase()))) return false
    const id = `${r.cohort}:${r.case_id}`
    if (ids.has(id)) return false
    ids.add(id); return true
  })
}
