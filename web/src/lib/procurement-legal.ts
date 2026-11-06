import { isModelRationales, type ModelRationales } from '@/lib/model-rationales'
import { isRagBundle, type RagBundle } from '@/lib/rag-rationales'
import { getProcessReview, type ProcessReview } from '@/lib/process-review'
import { getProcessRag, type ProcessRagBundle } from '@/lib/process-rag'

export const PROCUREMENT_VERSION = 'procurement_legal_v7'
export type ReviewStatus = 'review_candidate' | 'insufficient_evidence' | 'no_signal'
export type Context = {
  country: 'TR' | 'foreign' | 'unknown'
  institution_type: 'public_hospital' | 'private_hospital' | 'public_entity' | 'private_company' | 'unknown'
  procurement_scope: 'included' | 'exempt' | 'unknown'
  budget_scope: 'included' | 'exempt' | 'unknown'
  scope_reference: string
  acceptance_scope?: 'included' | 'exempt' | 'unknown'
  acceptance_scope_reference?: string
  audit_date: string
  data_origin: 'synthetic_demo' | 'synthetic_model_evidence' | 'user_supplied'
}
export type CaseInput = {
  context: Context
  invoices: Record<string, unknown>[]
  payments: Record<string, unknown>[]
  orders: Record<string, unknown>[]
  receipts: Record<string, unknown>[]
  receipts_complete: boolean
  payments_complete: boolean
  exception_note?: string
  provider: 'template' | 'ollama'
  model_case?: { cohort: string; identity: string }
  order_lines?: Record<string, unknown>[]
  invoice_lines?: Record<string, unknown>[]
  receipt_lines?: Record<string, unknown>[]
  order_lines_complete?: boolean
  invoice_lines_complete?: boolean
  receipt_lines_complete?: boolean
}
export type Source = {
  id: string; law: string; article: string; title: string; authority: string; url: string
  summary: string; mapping_limit: string; edition: string; accessed_on: string; card_sha256: string
  temporal_validation: boolean; document_sha256: string | null; current_source_url?: string
  source_integrity: 'verified' | 'failed'; verification_scope: string; verified_through: string
  effective_from: string | null; effective_to: string | null
  provision_versions?: { version_id: string; effective_from: string; effective_to: string | null; verified_through: string; excerpt_ids: string[] }[]
  source_excerpts: { id: string; document_id: string; text: string; text_sha256: string; verified: boolean; document_sha256: string | null }[]
}
export type DateResolution = { date: string; status: string; version_id: string | null; document_sha256: string[]; excerpt_ids: string[]; document_urls?: string[]; effective_from: string | null; effective_to: string | null; verified_through?: string }
export type LegalReference = { source_id: string; connection: string; applicability: { eligibility: 'candidate' | 'unknown' | 'out_of_scope'; temporal_status: 'verified' | 'partial' | 'unverified' | 'integrity_failed'; date_resolutions: DateResolution[]; transaction_dates: string[]; reasons: string[]; legal_conclusion_allowed: false } }
export type SourceVerification = { checked_on: string; registry_sha256: string; verified_documents: number; total_documents: number; verified_excerpts: number; legal_validation: false; documents: { id: string; url: string; sha256: string; verified: boolean; error: string | null }[] }
export type ThresholdCheck = { order_id: string; date: string; status: 'compared' | 'insufficient_evidence' | 'not_applicable'; missing_information: string[]; above_limit: boolean | null; amount?: string; currency?: string; limit: { amount: string; currency: string; version_id: string; effective_from: string; effective_to: string; status: 'verified'; document_sha256: string } | null; legal_verdict: 'not_determined' }
export type Finding = {
  id: string; control: string; title: string; status: ReviewStatus; observation: string; fact_ids: string[]
  legal_references: LegalReference[]
  missing_information: string[]; alternative_explanations: string[]; legal_verdict: 'not_determined'
  threshold_pattern?: { status: string; reason?: string; limit_amount?: string; combined_amount?: string; currency?: string; each_at_or_below?: boolean; combined_above?: boolean; purpose_proven?: false }
}
export type ReviewResult = {
  review_session_id?: string
  model_rationales?: ModelRationales
  rag_rationales?: RagBundle
  process_review?: ProcessReview
  process_rag_rationales?: ProcessRagBundle
  model_review?: { packet_id: string; synthetic: true; model_sha256: string; prediction_lock_sha256: string; classification_promoted: false; complete_required_evidence_verified: false; record_count: number; primary_record_count: number; decision_status: ReviewStatus; source_date_policy: string; retrieval_truncated: { table: string; available: number; returned: number }[]; system1: { predicted_class: string; target_score: number; threshold: number; target_alarm: boolean } }
  version: string; case_sha256: string; context: Context
  controls: { id: string; title: string; status: ReviewStatus; evaluated: number; excluded: number; limitations: string[] }[]
  findings: Finding[]
  facts: { id: string; label: string; value: string; evidence_ids: string[] }[]
  evidence: { id: string; table: string; record: Record<string, unknown>; source_record?: { id: string; table: string; role: string; fields: Record<string, unknown> } }[]
  sources: Source[]
  source_verification: SourceVerification
  threshold_checks: ThresholdCheck[]
  analysis_sha256: string; engine_sha256: string
  explanation: { mode: 'template_only' | 'template_fallback' | 'llm_draft'; reason: string; attempts: number; legal_validation: false; semantic_validation: false; claims: { finding_id: string; statement: string; fact_ids: string[]; source_ids: string[] }[] }
  submitted_exception: string | null
  data_completeness: { receipts: boolean; payments: boolean; order_lines: boolean; invoice_lines: boolean; receipt_lines: boolean }
  legal_validation: false; semantic_validation: false; included_in_benchmark: false
  real_precision: null; real_recall: null; confirmed_violation_count: null
}
export type Examples = { version: string; items: { id: string; title: string; payload: CaseInput }[] }
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(s => typeof s === 'string')
const statuses = ['review_candidate', 'insufficient_evidence', 'no_signal']
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const official = (v: unknown) => typeof v === 'string' && /^https:\/\/[^/]+\.gov\.tr\//.test(v)

export function isCaseInput(v: unknown): v is CaseInput {
  return object(v) && object(v.context) && typeof v.context.audit_date === 'string'
    && ['TR', 'foreign', 'unknown'].includes(String(v.context.country))
    && ['public_hospital', 'private_hospital', 'public_entity', 'private_company', 'unknown'].includes(String(v.context.institution_type))
    && ['included', 'exempt', 'unknown'].includes(String(v.context.procurement_scope))
    && ['included', 'exempt', 'unknown'].includes(String(v.context.budget_scope))
    && typeof v.context.scope_reference === 'string'
    && ['synthetic_demo', 'synthetic_model_evidence', 'user_supplied'].includes(String(v.context.data_origin))
    && (v.model_case === undefined || (object(v.model_case) && typeof v.model_case.cohort === 'string' && /^(synb2b|finrca)_[0-9]+$/.test(v.model_case.cohort) && typeof v.model_case.identity === 'string' && v.model_case.identity.length > 0 && v.model_case.identity.length <= 120))
    && ['invoices', 'payments', 'orders', 'receipts'].every(k => Array.isArray(v[k]) && v[k].length <= 200 && v[k].every(object))
    && typeof v.receipts_complete === 'boolean' && typeof v.payments_complete === 'boolean'
    && ['order_lines', 'invoice_lines', 'receipt_lines'].every(k => v[k] === undefined || (Array.isArray(v[k]) && v[k].length <= 400 && v[k].every(object)))
    && ['order_lines_complete', 'invoice_lines_complete', 'receipt_lines_complete'].every(k => v[k] === undefined || typeof v[k] === 'boolean')
    && (v.context.acceptance_scope === undefined || ['included', 'exempt', 'unknown'].includes(String(v.context.acceptance_scope)))
}

export function isReviewResult(v: unknown): v is ReviewResult {
  if (object(v) && v.model_review !== undefined) {
    const m = v.model_review
    if (!object(m) || !hash(m.packet_id) || !hash(m.model_sha256) || !hash(m.prediction_lock_sha256) || m.synthetic !== true || m.classification_promoted !== false || m.complete_required_evidence_verified !== false || !object(m.system1)) return false
    const s = m.system1
    if (typeof s.predicted_class !== 'string' || typeof s.target_alarm !== 'boolean' || !['target_score', 'threshold'].every(k => typeof s[k] === 'number' && Number.isFinite(s[k]) && Number(s[k]) >= 0 && Number(s[k]) <= 1)) return false
    const targets = ['invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching']
    if (![...targets, 'normal', 'outside', 'insufficient_evidence'].includes(s.predicted_class)
      || (s.target_alarm && (!targets.includes(s.predicted_class) || Number(s.target_score) < Number(s.threshold)))
      || (!s.target_alarm && targets.includes(s.predicted_class))
      || (['normal', 'outside'].includes(s.predicted_class) && Number(s.target_score) >= Number(s.threshold))
      || m.decision_status !== (s.target_alarm ? 'review_candidate' : s.predicted_class === 'insufficient_evidence' ? 'insufficient_evidence' : 'no_signal')
      || !Number.isSafeInteger(m.record_count) || Number(m.record_count) < 0 || !Number.isSafeInteger(m.primary_record_count)
      || Number(m.primary_record_count) < 0 || Number(m.primary_record_count) > Number(m.record_count) || typeof m.source_date_policy !== 'string'
      || !Array.isArray(m.retrieval_truncated) || !m.retrieval_truncated.every(t => object(t) && typeof t.table === 'string'
        && Number.isSafeInteger(t.available) && Number.isSafeInteger(t.returned) && Number(t.returned) >= 0 && Number(t.available) > Number(t.returned))) return false
  }
  if (!object(v) || ![PROCUREMENT_VERSION, 'procurement_legal_v6', 'procurement_legal_v5', 'procurement_legal_v4'].includes(String(v.version)) || v.legal_validation !== false || v.semantic_validation !== false
    || v.included_in_benchmark !== false || v.confirmed_violation_count !== null || v.real_precision !== null || v.real_recall !== null
    || !hash(v.case_sha256) || !hash(v.analysis_sha256) || !hash(v.engine_sha256) || !object(v.context)) return false
  const completeness = v.data_completeness
  if (!object(completeness) || !['receipts', 'payments', 'order_lines', 'invoice_lines', 'receipt_lines'].every(k => typeof completeness[k] === 'boolean')) return false
  if (!Array.isArray(v.controls) || !v.controls.every(c => object(c) && typeof c.id === 'string' && typeof c.title === 'string'
    && statuses.includes(String(c.status)) && typeof c.evaluated === 'number' && typeof c.excluded === 'number' && strings(c.limitations))) return false
  if (!Array.isArray(v.facts) || !v.facts.every(f => object(f) && typeof f.id === 'string' && typeof f.label === 'string' && typeof f.value === 'string' && strings(f.evidence_ids))) return false
  if (!Array.isArray(v.evidence) || !v.evidence.every(e => object(e) && typeof e.id === 'string' && typeof e.table === 'string' && object(e.record)
    && (e.source_record === undefined || (object(e.source_record) && typeof e.source_record.id === 'string' && typeof e.source_record.table === 'string' && typeof e.source_record.role === 'string' && object(e.source_record.fields))))) return false
  if (v.model_review !== undefined && object(v.model_review)) {
    const model = v.model_review
    const modelRecords = v.evidence.filter(e => e.table === 'model_records')
    const control = v.controls.find(c => c.id === 'model_alarm')
    if (modelRecords.length !== model.record_count || modelRecords.some(e => !object(e.source_record))
      || modelRecords.filter(e => object(e.source_record) && e.source_record.role === 'primary').length !== model.primary_record_count
      || !control || control.status !== model.decision_status || !Array.isArray(model.retrieval_truncated)
      || new Set(model.retrieval_truncated.map(t => t.table)).size !== model.retrieval_truncated.length
      || !model.retrieval_truncated.every(t => modelRecords.filter(e => object(e.source_record) && e.source_record.table === t.table).length === t.returned)) return false
  }
  if (!Array.isArray(v.sources) || !v.sources.every(s => object(s) && ['id', 'law', 'article', 'title', 'authority', 'url', 'summary', 'mapping_limit', 'edition', 'accessed_on', 'verification_scope', 'verified_through'].every(k => typeof s[k] === 'string')
    && typeof s.temporal_validation === 'boolean' && ['verified', 'failed'].includes(String(s.source_integrity))
    && hash(s.card_sha256) && (s.document_sha256 === null || hash(s.document_sha256))
    && !(s.temporal_validation && (s.document_sha256 === null || s.source_integrity !== 'verified'))
    && official(s.url) && (s.current_source_url === undefined || official(s.current_source_url))
    && Array.isArray(s.source_excerpts) && s.source_excerpts.every(e => object(e) && ['id', 'document_id', 'text'].every(k => typeof e[k] === 'string') && hash(e.text_sha256) && typeof e.verified === 'boolean'))) return false
  if (!Array.isArray(v.findings) || !v.findings.every(f => object(f) && ['id', 'control', 'title', 'observation'].every(k => typeof f[k] === 'string')
    && statuses.includes(String(f.status)) && f.legal_verdict === 'not_determined' && strings(f.fact_ids) && strings(f.missing_information) && strings(f.alternative_explanations)
    && Array.isArray(f.legal_references) && f.legal_references.every(r => object(r) && typeof r.source_id === 'string' && typeof r.connection === 'string' && r.connection.length > 0 && object(r.applicability)
      && ['candidate', 'unknown', 'out_of_scope'].includes(String(r.applicability.eligibility)) && ['verified', 'partial', 'unverified', 'integrity_failed'].includes(String(r.applicability.temporal_status))
      && r.applicability.legal_conclusion_allowed === false && strings(r.applicability.transaction_dates) && strings(r.applicability.reasons)
      && Array.isArray(r.applicability.date_resolutions) && r.applicability.date_resolutions.every(d => object(d) && typeof d.date === 'string'
        && ['verified', 'not_verified', 'repealed', 'no_version_at_date', 'ambiguous_versions', 'integrity_failed', 'beyond_verification_date'].includes(String(d.status))
        && strings(d.excerpt_ids) && strings(d.document_sha256) && d.document_sha256.every(hash)
        && (d.document_urls === undefined || (strings(d.document_urls) && d.document_urls.every(official))))))) return false
  const verification = v.source_verification
  if (!object(verification) || typeof verification.checked_on !== 'string' || !hash(verification.registry_sha256) || !hash(v.analysis_sha256)
    || verification.legal_validation !== false || typeof verification.verified_documents !== 'number' || typeof verification.total_documents !== 'number'
    || !Array.isArray(verification.documents) || !verification.documents.every(d => object(d) && typeof d.id === 'string' && official(d.url) && hash(d.sha256) && typeof d.verified === 'boolean')
    || verification.total_documents !== verification.documents.length || verification.verified_documents !== verification.documents.filter(d => d.verified).length) return false
  if (!Array.isArray(v.threshold_checks) || !v.threshold_checks.every(t => object(t) && typeof t.order_id === 'string' && typeof t.date === 'string'
    && ['compared', 'insufficient_evidence', 'not_applicable'].includes(String(t.status)) && strings(t.missing_information) && t.legal_verdict === 'not_determined'
    && (t.status !== 'compared' || (typeof t.above_limit === 'boolean' && object(t.limit) && t.limit.status === 'verified' && hash(t.limit.document_sha256)
      && typeof t.limit.amount === 'string' && typeof t.limit.version_id === 'string' && typeof t.limit.effective_from === 'string' && typeof t.limit.effective_to === 'string')))) return false
  const e = v.explanation
  if (!object(e) || !['template_only', 'template_fallback', 'llm_draft'].includes(String(e.mode)) || typeof e.reason !== 'string'
    || typeof e.attempts !== 'number' || e.legal_validation !== false || e.semantic_validation !== false
    || !Array.isArray(e.claims) || !e.claims.every(c => object(c) && typeof c.finding_id === 'string' && typeof c.statement === 'string' && strings(c.fact_ids) && strings(c.source_ids))) return false
  const facts = new Set(v.facts.map(f => f.id))
  const sources = new Set(v.sources.map(s => s.id))
  const temporallyVerifiedSources = new Set(v.sources.filter(s => s.temporal_validation && s.source_integrity === 'verified').map(s => s.id))
  const evidence = new Set(v.evidence.map(r => r.id))
  const findings = v.findings
  const sameIds = (a: string[], b: string[]) => {
    const left = [...a].sort(), right = [...b].sort()
    return left.length === right.length && left.every((id, i) => id === right[i])
  }
  if (e.claims.length !== v.findings.length || new Set(e.claims.map(c => c.finding_id)).size !== v.findings.length
    || !e.claims.every(c => {
      const finding = findings.find(f => f.id === c.finding_id)
      if (!finding || !sameIds(c.fact_ids, finding.fact_ids)) return false
      const permitted = finding.legal_references.filter((r: LegalReference) => r.applicability.eligibility === 'candidate' && r.applicability.temporal_status === 'verified').map((r: LegalReference) => r.source_id)
      return sameIds(c.source_ids, permitted)
    })) return false
  if ('model_rationales' in v && !isModelRationales(v.model_rationales, v as unknown as ReviewResult)) return false
  if ('rag_rationales' in v && !isRagBundle(v.rag_rationales, v as unknown as ReviewResult)) return false
  if ('process_review' in v && !getProcessReview(v as unknown as ReviewResult)) return false
  if ('process_rag_rationales' in v && !getProcessRag(v as unknown as ReviewResult)) return false
  return facts.size === v.facts.length && evidence.size === v.evidence.length && sources.size === v.sources.length
    && new Set(v.findings.map(f => f.id)).size === v.findings.length && new Set(v.controls.map(c => c.id)).size === v.controls.length
    && v.facts.every(f => f.evidence_ids.every((id: string) => evidence.has(id)))
    && v.findings.every(f => f.fact_ids.every((id: string) => facts.has(id)) && f.legal_references.every((r: LegalReference) => sources.has(r.source_id)
      && (r.applicability.temporal_status !== 'verified' || (temporallyVerifiedSources.has(r.source_id)
        && r.applicability.date_resolutions.length > 0 && r.applicability.date_resolutions.every(d => d.status === 'verified' && typeof d.version_id === 'string' && d.excerpt_ids.length > 0 && d.document_sha256.length > 0)))))
}

export async function reviewProcurement(input: CaseInput, signal: AbortSignal): Promise<ReviewResult> {
  const response = await fetch('/api/procurement-legal/review', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input), signal })
  if (!response.ok) {
    if (response.status === 422) throw new Error('Veri biçimi veya kayıt bağlantıları geçersiz. Tarihleri, tutarları, benzersiz kimlikleri ve kurum kapsamını kontrol edin.')
    if (response.status === 413) throw new Error('Veri en fazla 256 KiB olabilir; daha küçük bir kayıt grubu seçin.')
    if (response.status === 429) throw new Error('Bir yerel açıklama hazırlanıyor. Tamamlandığında yeniden deneyin.')
    throw new Error('İnceleme hazırlanamadı. Sunucu bağlantısını kontrol edip yeniden deneyin.')
  }
  const result: unknown = await response.json()
  if (!isReviewResult(result)) throw new Error('Sonucun kanıt ve mevzuat kapsamı doğrulanamadı. İncelemeyi yeniden çalıştırın.')
  return result
}
