import { validGeneration, type BatchGeneration } from '@/lib/generation'
import type { CaseInput, ReviewResult } from '@/lib/procurement-legal'
export type Tender = { id: string; procedure: string; approval_date?: string; approval_reference: string; contract_date?: string; contract_reference: string; participant_count: number; notifications_complete: boolean; special_regime: string; complaint_status: string; notices: { recipient_id: string; notice_date?: string; reference: string }[] }
export type TenderInput = { format: 'procurement_tender_v1'; context: CaseInput['context']; provider: 'template' | 'ollama'; tenders: Tender[] }
export type TenderReview = { version: 'procurement_tender_v1'; base_analysis_sha256: string; review_sha256: string; input: TenderInput; mode: string; attempts: number; generation?: BatchGeneration; legal_validation: false; source: { law: string; effective_from: string; verified_through: string; temporal_basis: string; documents: Record<string, { url: string }>; excerpts: { id: string; text: string }[] }; limitations: string[]; checks: { id: string; tender_id: string; title: string; status: string; reason: string }[]; entries: { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible'; tender_id: string; title: string; observation: string; status: string; state: string; legal_verdict: 'not_determined'; facts: { id: string; label: string; value: string }[]; arguments: { id: string; law: string; article: string; state: string; conditional_application: string; source_excerpts: { id: string; text: string }[] }[]; questions: { id: string; text: string }[]; counterpoints: { id: string; text: string }[]; selection: { argument_ids: string[] } | null }[] }
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
export function isTenderInput(v: unknown): v is TenderInput {
  return object(v) && v.format === 'procurement_tender_v1' && ['template', 'ollama'].includes(String(v.provider)) && object(v.context)
    && ['country', 'institution_type', 'procurement_scope', 'scope_reference', 'audit_date', 'data_origin'].every(k => typeof (v.context as Record<string, unknown>)[k] === 'string')
    && Array.isArray(v.tenders) && v.tenders.length > 0 && v.tenders.length <= 40 && v.tenders.every(t => object(t) && typeof t.id === 'string' && typeof t.procedure === 'string'
      && ['approval_reference', 'contract_reference', 'special_regime', 'complaint_status'].every(k => typeof t[k] === 'string') && typeof t.notifications_complete === 'boolean' && Number.isSafeInteger(t.participant_count)
      && Array.isArray(t.notices) && t.notices.every(n => object(n) && typeof n.recipient_id === 'string' && typeof n.reference === 'string'))
}
export function isTenderReview(v: unknown, hash: string): v is TenderReview {
  if (!object(v) || v.version !== 'procurement_tender_v1' || v.base_analysis_sha256 !== hash || !isTenderInput(v.input) || v.legal_validation !== false || v.semantic_validation !== false || v.confirmed_violation_count !== null
    || typeof v.review_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(v.review_sha256) || !validGeneration(v) || !['template', 'llm_selection', 'llm_partial', 'fallback', 'no_eligible_basis'].includes(String(v.mode))
    || !object(v.source) || !Array.isArray(v.source.excerpts) || !object(v.source.documents) || !Array.isArray(v.limitations) || !v.limitations.every(x => typeof x === 'string')
    || !Array.isArray(v.checks) || !Array.isArray(v.entries)) return false
  if (!['law', 'effective_from', 'verified_through', 'temporal_basis'].every(k => typeof (v.source as Record<string, unknown>)[k] === 'string')) return false
  const excerpts = v.source.excerpts
  return v.checks.every(c => object(c) && ['id', 'tender_id', 'title', 'reason'].every(k => typeof c[k] === 'string') && ['review_candidate', 'insufficient_evidence', 'no_signal', 'excluded'].includes(String(c.status)))
    && v.entries.every(e => object(e) && ['finding_id', 'tender_id', 'title', 'observation'].every(k => typeof e[k] === 'string') && e.legal_verdict === 'not_determined'
      && ['review_candidate', 'insufficient_evidence'].includes(String(e.status)) && ['conditional_concern', 'insufficient_basis'].includes(String(e.state))
      && Array.isArray(e.facts) && e.facts.every(f => object(f) && ['id', 'label', 'value'].every(k => typeof f[k] === 'string'))
      && Array.isArray(e.questions) && e.questions.every(q => object(q) && typeof q.id === 'string' && typeof q.text === 'string')
      && Array.isArray(e.counterpoints) && e.counterpoints.every(q => object(q) && typeof q.id === 'string' && typeof q.text === 'string')
      && Array.isArray(e.arguments) && e.arguments.every(a => object(a) && a.source_id === 'TR-4734-41' && typeof a.conditional_application === 'string' && typeof a.law === 'string' && ['41/1', '41/3'].includes(String(a.article))
        && Array.isArray(a.source_excerpts) && a.source_excerpts.every(x => object(x) && excerpts.some(original => object(original) && original.id === x.id && original.text === x.text))))
}
export function getTenderReview(result: ReviewResult): TenderReview | undefined {
  const value = (result as ReviewResult & { tender_review?: unknown }).tender_review
  return isTenderReview(value, result.analysis_sha256) ? value : undefined
}
export const blankTender = (): TenderInput => ({ format: 'procurement_tender_v1', context: { country: 'unknown', institution_type: 'unknown', procurement_scope: 'unknown', budget_scope: 'unknown', acceptance_scope: 'unknown', scope_reference: '', acceptance_scope_reference: '', audit_date: new Date().toLocaleDateString('sv-SE'), data_origin: 'user_supplied' }, provider: 'template', tenders: [{ id: '', procedure: 'unknown', approval_reference: '', contract_reference: '', participant_count: 1, notifications_complete: false, special_regime: 'unknown', complaint_status: 'unknown', notices: [{ recipient_id: '', reference: '' }] }] })
