import { validGeneration, type BatchGeneration } from '@/lib/generation'
import type { Context, ReviewResult, Source } from '@/lib/procurement-legal'
export type PaymentRow = Record<string, string | undefined>
export type PaymentInput = { format: 'procurement_payment_v1'; context: Context; provider: 'template' | 'ollama'; invoices: PaymentRow[]; payments: PaymentRow[]; bank_transactions: PaymentRow[]; allocations: PaymentRow[]; payments_complete: boolean; bank_extract_complete: boolean; allocations_complete: boolean }
type Text = { id: string; text: string }
export type PaymentReview = { version: 'procurement_payment_v1'; base_analysis_sha256: string; review_sha256: string; input: PaymentInput; mode: string; attempts: number; generation?: BatchGeneration; source_promotion_allowed: false; llm_role: 'follow_up_selection_only'; legal_validation: false; source: Source; limitations: string[]; checks: { id: string; control: string; title: string; status: string; observation: string; missing_information: string[] }[]; evidence: { id: string; table: string; record: Record<string, unknown> }[]; entries: { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible'; control: string; title: string; status: string; observation: string; legal_state: 'insufficient_basis' | 'no_legal_basis'; legal_verdict: 'not_determined'; legal_reference: { source_id: string; connection: string; applicability: { eligibility: string; temporal_status: string } }; facts: { id: string; label: string; value: string; evidence_ids: string[] }[]; questions: Text[]; counterpoints: Text[]; selection: { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible'; fact_ids: string[]; question_ids: string[] } }[] }
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
const fields = (v: Record<string, unknown>, names: string[]) => names.every(k => typeof v[k] === 'string')
const texts = (v: unknown): v is Text[] => Array.isArray(v) && v.every(x => object(x) && fields(x, ['id', 'text']))
export function isPaymentInput(v: unknown): v is PaymentInput {
  return object(v) && v.format === 'procurement_payment_v1' && object(v.context) && fields(v.context, ['country', 'institution_type', 'procurement_scope', 'budget_scope', 'scope_reference', 'audit_date', 'data_origin'])
    && ['template', 'ollama'].includes(String(v.provider)) && ['payments_complete', 'bank_extract_complete', 'allocations_complete'].every(k => typeof v[k] === 'boolean')
    && ['invoices', 'payments', 'bank_transactions', 'allocations'].every(k => Array.isArray(v[k]) && v[k].length <= (k === 'allocations' ? 400 : 200) && v[k].every(r => object(r) && typeof r.id === 'string' && Object.values(r).every(x => typeof x === 'string')))
}
export function getPaymentReview(result: ReviewResult): PaymentReview | undefined {
  const v = (result as ReviewResult & { payment_review?: unknown }).payment_review
  if (!object(v) || v.version !== 'procurement_payment_v1' || v.base_analysis_sha256 !== result.analysis_sha256 || !isPaymentInput(v.input)
    || v.legal_validation !== false || v.semantic_validation !== false || v.confirmed_violation_count !== null || v.source_promotion_allowed !== false || v.llm_role !== 'follow_up_selection_only'
    || typeof v.review_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(v.review_sha256) || !validGeneration(v) || !['template', 'llm_selection', 'llm_partial', 'fallback', 'no_findings'].includes(String(v.mode))
    || !strings(v.limitations) || !object(v.source) || v.source.id !== 'TR-5018-33' || !Array.isArray(v.checks) || !Array.isArray(v.entries)
    || !Array.isArray(v.evidence) || !v.evidence.every(r => object(r) && fields(r, ['id', 'table']) && object(r.record))) return undefined
  const ids = new Set((v.evidence as { id: string }[]).map(r => r.id))
  if (!v.checks.every(c => object(c) && fields(c, ['id', 'title', 'observation', 'control']) && ['review_candidate', 'insufficient_evidence', 'no_signal', 'excluded'].includes(String(c.status)) && strings(c.missing_information))) return undefined
  if (!v.entries.every(e => object(e) && fields(e, ['finding_id', 'title', 'status', 'observation', 'control']) && ['insufficient_basis', 'no_legal_basis'].includes(String(e.legal_state)) && e.legal_verdict === 'not_determined'
    && Array.isArray(e.facts) && e.facts.every(f => object(f) && fields(f, ['id', 'label', 'value']) && strings(f.evidence_ids) && f.evidence_ids.every(id => ids.has(id)))
    && object(e.legal_reference) && e.legal_reference.source_id === 'TR-5018-33' && typeof e.legal_reference.connection === 'string' && object(e.legal_reference.applicability)
    && texts(e.questions) && texts(e.counterpoints) && object(e.selection) && strings(e.selection.fact_ids) && strings(e.selection.question_ids)
    && e.selection.finding_id === e.finding_id && e.selection.question_ids.every(id => (e.questions as Text[]).some(q => q.id === id)))) return undefined
  return v as unknown as PaymentReview
}
export const blankPaymentInput = (): PaymentInput => ({ format: 'procurement_payment_v1', context: { country: 'unknown', institution_type: 'unknown', procurement_scope: 'unknown', budget_scope: 'unknown', scope_reference: '', audit_date: new Date().toLocaleDateString('sv-SE'), data_origin: 'user_supplied' }, provider: 'template', invoices: [], payments: [], bank_transactions: [], allocations: [], payments_complete: false, bank_extract_complete: false, allocations_complete: false })
