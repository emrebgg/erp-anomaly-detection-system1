import { validGeneration, type BatchGeneration } from '@/lib/generation'
import type { ReviewResult } from '@/lib/procurement-legal'

export const REASONING_STATES = { conditional_concern: 'Koşullu aykırılık şüphesi', context_only: 'Yalnız bağlam sağlayan hüküm', insufficient_basis: 'Hukuki dayanak tamamlanmadı', no_legal_basis: 'Mevzuat eşlemesi yapılmadı' } as const
export type ReasoningState = keyof typeof REASONING_STATES
export type LegalArgument = { id: string; source_id: string; role: 'identity_context' | 'normative_condition'; state: ReasoningState; law: string; article: string; norm_paraphrase: string; rule_connection: string; conditional_application: string; mapping_limit: string; source_excerpts: { id: string; text: string; verified: true }[] }
export type ReasoningEntry = { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible'; control: string; state: ReasoningState; evidence_ids: string[]; arguments: LegalArgument[]; questions: { id: string; text: string }[]; counterpoints: { id: string; text: string }[]; unmapped_reason: string | null; legal_verdict: 'not_determined'; selection: { argument_ids: string[]; question_ids: string[]; counterpoint_ids: string[]; stance: 'conditional_concern' | 'context_only' | 'abstain' } | null }
export type LegalReasoning = { version: 'procurement_reasoning_v1'; analysis_sha256: string; rationale_sha256: string; mode: 'template' | 'llm_selection' | 'llm_partial' | 'fallback' | 'no_eligible_basis'; attempts: number; generation?: BatchGeneration; entries: ReasoningEntry[]; legal_validation: false; semantic_validation: false; confirmed_violation_count: null; selection_validation: true }
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
export function isLegalReasoning(v: unknown, result: ReviewResult): v is LegalReasoning {
  if (!object(v) || v.version !== 'procurement_reasoning_v1' || v.analysis_sha256 !== result.analysis_sha256 || v.engine_sha256 !== result.engine_sha256
    || v.case_sha256 !== result.case_sha256 || v.registry_sha256 !== result.source_verification.registry_sha256 || v.legal_validation !== false || v.semantic_validation !== false || v.confirmed_violation_count !== null
    || v.selection_validation !== true || typeof v.rationale_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(v.rationale_sha256)
    || !validGeneration(v) || !['template', 'llm_selection', 'llm_partial', 'fallback', 'no_eligible_basis'].includes(String(v.mode)) || !Array.isArray(v.entries) || v.entries.length !== result.findings.length) return false
  const ids = new Set<string>()
  return v.entries.every(e => {
    if (!object(e) || typeof e.finding_id !== 'string' || ids.has(e.finding_id) || !Object.hasOwn(REASONING_STATES, String(e.state)) || e.legal_verdict !== 'not_determined') return false
    ids.add(e.finding_id)
    const finding = result.findings.find(f => f.id === e.finding_id)
    if (!finding || e.control !== finding.control || !strings(e.evidence_ids) || !Array.isArray(e.arguments) || !Array.isArray(e.questions) || !Array.isArray(e.counterpoints)) return false
    const questions = e.questions, counters = e.counterpoints, args = e.arguments
    if (!questions.every(q => object(q) && typeof q.id === 'string' && typeof q.text === 'string') || !counters.every(q => object(q) && typeof q.id === 'string' && typeof q.text === 'string')) return false
    if (!args.every(a => {
      if (!object(a) || typeof a.id !== 'string' || typeof a.source_id !== 'string' || !['identity_context', 'normative_condition'].includes(String(a.role)) || !Object.hasOwn(REASONING_STATES, String(a.state))
        || !['law', 'article', 'norm_paraphrase', 'rule_connection', 'conditional_application', 'mapping_limit'].every(k => typeof a[k] === 'string') || !Array.isArray(a.source_excerpts)) return false
      const ref = finding.legal_references.find(r => r.source_id === a.source_id)
      const source = result.sources.find(s => s.id === a.source_id)
      if (!ref || !source || a.id !== `${finding.id}:${source.id}` || a.law !== source.law || a.article !== source.article
        || a.norm_paraphrase !== source.summary || a.rule_connection !== ref.connection) return false
      if (a.state === 'conditional_concern' || a.state === 'context_only') {
        if (ref.applicability.eligibility !== 'candidate' || ref.applicability.temporal_status !== 'verified' || !a.source_excerpts.length) return false
        if (a.source_id === 'TR-213-230' && a.state !== 'context_only') return false
      }
      return a.source_excerpts.every(x => object(x) && typeof x.id === 'string' && typeof x.text === 'string' && x.verified === true
        && source.source_excerpts.some(original => original.id === x.id && original.text === x.text && original.verified === true))
    })) return false
    if (e.selection === null) return true
    const s = e.selection
    return object(s) && strings(s.argument_ids) && strings(s.question_ids) && strings(s.counterpoint_ids) && ['conditional_concern', 'context_only', 'abstain'].includes(String(s.stance))
      && s.argument_ids.every(id => args.some(a => object(a) && a.id === id && (a.state === 'conditional_concern' || a.state === 'context_only')))
      && s.question_ids.every(id => questions.some(q => object(q) && q.id === id)) && s.counterpoint_ids.every(id => counters.some(q => object(q) && q.id === id))
  })
}
