import { validGeneration, type BatchGeneration } from '@/lib/generation'
import type { CaseInput, ReviewResult } from '@/lib/procurement-legal'

export type Condition = 'met' | 'not_met' | 'unknown'
export type Increase = { id: string; decision_date: string; amount: string; currency: string; status: 'approved' | 'proposed' | 'cancelled'; reference: string; unforeseen_necessity: Condition; within_original_project: Condition; inseparable: Condition; same_contractor: Condition; conditions_reference: string }
export type Transfer = { id: string; transfer_date: string; reference: string; written_permission: Condition; permission_date?: string; permission_reference: string; compulsory_reason: Condition; initial_tender_qualifications: Condition; conditions_reference: string }
export type Contract = { id: string; contract_date: string; reference: string; contract_scope: string; scope_reference: string; procurement_method: string; subject: string; pricing: string; amount: string; currency: string; amount_basis: string; special_regime: string; increases_complete: boolean; transfer_documents_complete: boolean; increases: Increase[]; transfers: Transfer[] }
export type ContractInput = { format: 'procurement_contract_v1'; context: CaseInput['context']; provider: 'template' | 'ollama'; contracts: Contract[] }
type Text = { id: string; text: string }
export type ContractReview = { version: 'procurement_contract_v1'; base_analysis_sha256: string; review_sha256: string; input: ContractInput; mode: string; attempts: number; generation?: BatchGeneration; legal_validation: false; source: { law: string; effective_from: string; verified_through: string; temporal_basis: string; documents: Record<string, { url: string }>; excerpts: Text[] }; limitations: string[]; checks: { id: string; contract_id: string; title: string; status: string; reason: string; missing_information: string[] }[]; evidence: { id: string; table: string; record: Record<string, unknown> }[]; entries: { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible'; contract_id: string; title: string; observation: string; state: string; legal_verdict: 'not_determined'; facts: { id: string; label: string; value: string; evidence_ids: string[] }[]; arguments: { id: string; source_id: string; law: string; article: string; norm_paraphrase: string; rule_connection: string; conditional_application: string; source_excerpts: Text[] }[]; questions: Text[]; counterpoints: Text[]; selection: { argument_ids: string[]; question_ids: string[]; fact_ids: string[]; counterpoint_ids: string[]; stance: string } | null }[] }
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const strings = (v: Record<string, unknown>, keys: string[]) => keys.every(k => typeof v[k] === 'string')
const stringArray = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
const texts = (v: unknown) => Array.isArray(v) && v.every(x => object(x) && strings(x, ['id', 'text']))
const condition = (v: unknown) => ['met', 'not_met', 'unknown'].includes(String(v))
export function isContractInput(v: unknown): v is ContractInput {
  return object(v) && v.format === 'procurement_contract_v1' && ['template', 'ollama'].includes(String(v.provider)) && object(v.context)
    && strings(v.context, ['country', 'institution_type', 'procurement_scope', 'scope_reference', 'audit_date', 'data_origin'])
    && Array.isArray(v.contracts) && v.contracts.length > 0 && v.contracts.length <= 40 && v.contracts.every(c => object(c)
      && strings(c, ['id', 'contract_date', 'reference', 'contract_scope', 'scope_reference', 'procurement_method', 'subject', 'pricing', 'amount', 'currency', 'amount_basis', 'special_regime'])
      && typeof c.increases_complete === 'boolean' && typeof c.transfer_documents_complete === 'boolean'
      && Array.isArray(c.increases) && c.increases.every(r => object(r) && strings(r, ['id', 'decision_date', 'amount', 'currency', 'status', 'reference', 'conditions_reference']) && ['unforeseen_necessity', 'within_original_project', 'inseparable', 'same_contractor'].every(k => condition(r[k])))
      && Array.isArray(c.transfers) && c.transfers.every(r => object(r) && strings(r, ['id', 'transfer_date', 'reference', 'permission_reference', 'conditions_reference']) && (r.permission_date === undefined || typeof r.permission_date === 'string') && ['written_permission', 'compulsory_reason', 'initial_tender_qualifications'].every(k => condition(r[k]))))
}
export function getContractReview(result: ReviewResult): ContractReview | undefined {
  const v = (result as ReviewResult & { contract_review?: unknown }).contract_review
  if (!object(v) || v.version !== 'procurement_contract_v1' || v.base_analysis_sha256 !== result.analysis_sha256 || !isContractInput(v.input)
    || v.legal_validation !== false || v.semantic_validation !== false || v.confirmed_violation_count !== null || typeof v.review_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(v.review_sha256)
    || !validGeneration(v) || !['template', 'llm_selection', 'llm_partial', 'fallback', 'no_eligible_basis'].includes(String(v.mode)) || !stringArray(v.limitations) || !object(v.source) || !texts(v.source.excerpts)
    || !strings(v.source, ['law', 'effective_from', 'verified_through', 'temporal_basis']) || !object(v.source.documents) || !Object.values(v.source.documents).every(d => object(d) && typeof d.url === 'string')
    || !Array.isArray(v.checks) || !v.checks.every(c => object(c) && strings(c, ['id', 'contract_id', 'title', 'reason']) && ['review_candidate', 'insufficient_evidence', 'no_signal', 'excluded'].includes(String(c.status)) && stringArray(c.missing_information))
    || !Array.isArray(v.evidence) || !v.evidence.every(r => object(r) && strings(r, ['id', 'table']) && object(r.record)) || !Array.isArray(v.entries)) return undefined
  const excerpts = v.source.excerpts as Text[], evidence = v.evidence as { id: string }[]
  const valid = v.entries.every(e => object(e) && strings(e, ['finding_id', 'contract_id', 'title', 'observation']) && e.legal_verdict === 'not_determined' && ['conditional_concern', 'insufficient_basis'].includes(String(e.state))
    && Array.isArray(e.facts) && e.facts.every(f => object(f) && strings(f, ['id', 'label', 'value']) && stringArray(f.evidence_ids) && f.evidence_ids.every(id => evidence.some(r => r.id === id)))
    && texts(e.questions) && texts(e.counterpoints) && Array.isArray(e.arguments) && e.arguments.every(a => object(a) && strings(a, ['id', 'law', 'article', 'norm_paraphrase', 'rule_connection', 'conditional_application']) && ['TR-4735-16', 'TR-4735-24'].includes(String(a.source_id)) && texts(a.source_excerpts) && (a.source_excerpts as Text[]).every(x => excerpts.some(original => original.id === x.id && original.text === x.text)))
    && (e.selection === null || object(e.selection) && ['argument_ids', 'question_ids', 'fact_ids', 'counterpoint_ids'].every(k => stringArray((e.selection as Record<string, unknown>)[k]))))
  return valid ? v as unknown as ContractReview : undefined
}
export const blankContract = (): Contract => ({ id: '', contract_date: '', reference: '', contract_scope: 'unknown', scope_reference: '', procurement_method: 'unknown', subject: 'unknown', pricing: 'unknown', amount: '', currency: 'TRY', amount_basis: 'unknown', special_regime: 'unknown', increases_complete: false, transfer_documents_complete: false, increases: [], transfers: [] })
export const blankContractInput = (): ContractInput => ({ format: 'procurement_contract_v1', context: { country: 'unknown', institution_type: 'unknown', procurement_scope: 'unknown', budget_scope: 'unknown', acceptance_scope: 'unknown', acceptance_scope_reference: '', scope_reference: '', audit_date: new Date().toLocaleDateString('sv-SE'), data_origin: 'user_supplied' }, provider: 'template', contracts: [blankContract()] })
