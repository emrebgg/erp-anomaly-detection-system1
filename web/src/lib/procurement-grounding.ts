import type { CaseInput, ReviewResult } from '@/lib/procurement-legal'

const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
const equal = (a: unknown, b: string[]) => strings(a) && a.length === b.length && [...a].sort().join('\n') === [...b].sort().join('\n')
const dimensions: Record<string, string> = { line_quantity: 'quantity', line_acceptance: 'quantity', line_price: 'unit_price', payment_repeat: 'money', direct_documents: 'document_reference', approval_research_sequence: 'date' }
export type DocumentState = { evidence_id: string; approval_reference: 'present' | 'missing_reference'; research_reference: 'present' | 'missing_reference'; extract_complete: boolean }
export type GroundedClaim = { finding_id: string; statement: string; source_note: string; dimension: string; typed_supported: boolean; fact_ids: string[]; source_ids: string[]; atom_ids: string[]; document_states: DocumentState[] }
export type GroundedExplanation = {
  version: 'procurement_grounding_v1'; mode: 'evidence_template' | 'evidence_llm_style' | 'evidence_fallback'
  analysis_sha256: string; case_sha256: string; attempts: number; bounded_predicate_validation: true
  semantic_validation: false; legal_validation: false; claims: GroundedClaim[]; failure_code: string | null
  packet: { packet_sha256: string; analysis_sha256: string; entries: unknown[] }
}

export function isGroundedExplanation(v: unknown, current: ReviewResult): v is GroundedExplanation {
  if (!object(v) || v.version !== 'procurement_grounding_v1' || v.analysis_sha256 !== current.analysis_sha256 || v.case_sha256 !== current.case_sha256
    || v.semantic_validation !== false || v.legal_validation !== false || v.bounded_predicate_validation !== true
    || !['evidence_template', 'evidence_llm_style', 'evidence_fallback'].includes(String(v.mode))
    || ![0, 1].includes(Number(v.attempts)) || typeof v.attempts !== 'number' || (v.mode === 'evidence_template' && v.attempts !== 0)
    || !object(v.packet) || !hash(v.packet.packet_sha256) || v.packet.analysis_sha256 !== current.analysis_sha256
    || v.packet.semantic_validation !== false || v.packet.legal_validation !== false
    || !Array.isArray(v.packet.entries) || !Array.isArray(v.claims) || v.claims.length !== current.findings.length || v.packet.entries.length !== current.findings.length) return false
  const entries = v.packet.entries
  if (new Set(v.claims.map(c => object(c) && c.finding_id)).size !== current.findings.length
    || new Set(entries.map(e => object(e) && e.finding_id)).size !== current.findings.length) return false
  return v.claims.every(c => {
    if (!object(c)) return false
    const f = current.findings.find(f => f.id === c.finding_id)
    const entry = entries.find(e => object(e) && e.finding_id === c.finding_id)
    if (!f || !object(entry) || entry.control !== f.control || entry.status !== f.status) return false
    const sources = f.legal_references.filter(r => r.applicability.eligibility === 'candidate' && r.applicability.temporal_status === 'verified').map(r => r.source_id)
    const expectedDimension = c.typed_supported === true ? dimensions[f.control] : 'unclassified'
    if (!expectedDimension || c.dimension !== expectedDimension || entry.dimension !== c.dimension || entry.typed_supported !== c.typed_supported
      || typeof c.typed_supported !== 'boolean' || typeof c.statement !== 'string' || !c.statement || c.statement.length > 2000 || typeof c.source_note !== 'string'
      || !equal(c.fact_ids, f.fact_ids) || !equal(entry.fact_ids, f.fact_ids) || !equal(c.source_ids, sources) || !equal(entry.source_ids, sources)
      || !equal(c.atom_ids, [`OBS-${f.id}`]) || !Array.isArray(c.document_states) || !Array.isArray(entry.document_states)
      || JSON.stringify(c.document_states) !== JSON.stringify(entry.document_states)) return false
    return c.document_states.every(s => {
      if (!object(s)) return false
      const row = current.evidence.find(e => e.id === s.evidence_id && e.table === 'orders')
      return row && s.approval_reference === (row.record.approval_reference ? 'present' : 'missing_reference')
        && s.research_reference === (row.record.market_research_reference ? 'present' : 'missing_reference')
        && s.extract_complete === row.record.procurement_documents_complete
    })
  })
}

export async function groundedExplanation(input: CaseInput, current: ReviewResult, modelStyle: boolean, signal: AbortSignal): Promise<GroundedExplanation> {
  const response = await fetch('/api/procurement-grounding/explain', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ input: { ...input, provider: modelStyle ? 'ollama' : 'template' }, expected_analysis_sha256: current.analysis_sha256 }), signal })
  if (!response.ok) {
    if (response.status === 409) throw new Error('Kayıtlar veya kaynaklar değişti. İncelemeyi yeniden hazırlayın.')
    if (response.status === 429) throw new Error('Yerel model başka bir açıklama hazırlıyor. Daha sonra tekrar deneyin.')
    throw new Error('Kanıta bağlı açıklama hazırlanamadı. Mevcut inceleme gözlemini kullanabilirsiniz.')
  }
  const value: unknown = await response.json()
  if (!isGroundedExplanation(value, current)) throw new Error('Açıklama bu incelemenin ölçü ve belge bilgileriyle eşleşmedi.')
  return value
}

export type GroundingStudy = {
  archived?: boolean
  version: 'procurement_grounding_v1'; verified: true; synthetic: true; expert_validated: false; independent_holdout: false
  semantic_accuracy: null; legal_accuracy: null; human_readability: null; cases: number; groups: number; active_cases: number; no_call_cases: number
  actual_attempts: number; unique_requests: number; deduplicated_reuses: number; report_sha256: string
  arms: Record<'schema_base' | 'schema_typed' | 'bounded', { unique_requests: number; case_opportunities: number; deduplicated_reuses: number; contract_pass_unique: number; contract_rate_unique: number; contract_pass_cases: number }>
  primary: { unique_pairs: number; mean_difference: number }
  typed_template: { claims: number; calls: 0; typed_supported_claims: number; unclassified_claims: number }
}
export function isGroundingStudy(v: unknown): v is GroundingStudy {
  if (!object(v) || v.version !== 'procurement_grounding_v1' || v.verified !== true || v.synthetic !== true || v.expert_validated !== false || v.independent_holdout !== false
    || v.legal_accuracy !== null || v.semantic_accuracy !== null || v.human_readability !== null || !hash(v.report_sha256) || !object(v.arms)
    || !['cases', 'groups', 'active_cases', 'no_call_cases', 'actual_attempts', 'unique_requests', 'deduplicated_reuses'].every(k => Number.isSafeInteger(v[k]) && Number(v[k]) >= 0)
    || Number(v.cases) !== Number(v.active_cases) + Number(v.no_call_cases) || Number(v.groups) > Number(v.cases)
    || v.actual_attempts !== v.unique_requests || Number(v.deduplicated_reuses) !== Number(v.active_cases)*3-Number(v.unique_requests)) return false
  const arms = v.arms
  if (!['schema_base', 'schema_typed', 'bounded'].every(key => {
    const a = arms[key]
    return object(a) && ['unique_requests', 'case_opportunities', 'deduplicated_reuses', 'contract_pass_unique', 'contract_pass_cases'].every(k => Number.isSafeInteger(a[k]) && Number(a[k]) >= 0)
      && Number(a.unique_requests) > 0 && a.case_opportunities === v.active_cases && Number(a.deduplicated_reuses) === Number(a.case_opportunities)-Number(a.unique_requests)
      && Number(a.contract_pass_unique) <= Number(a.unique_requests) && Number(a.contract_pass_cases) <= Number(a.case_opportunities)
      && typeof a.contract_rate_unique === 'number' && Math.abs(a.contract_rate_unique-Number(a.contract_pass_unique)/Number(a.unique_requests)) < 1e-12
  })) return false
  const total = ['schema_base', 'schema_typed', 'bounded'].reduce((n, key) => n+Number((arms[key] as Record<string, unknown>).unique_requests), 0)
  const base = arms.schema_base as Record<string, unknown>, typed = arms.schema_typed as Record<string, unknown>
  return total === v.unique_requests && object(v.primary) && typeof v.primary.mean_difference === 'number'
    && Number.isFinite(v.primary.mean_difference) && Math.abs(v.primary.mean_difference) <= 1
    && Math.abs(v.primary.mean_difference-(Number(typed.contract_rate_unique)-Number(base.contract_rate_unique))) < 1e-12
    && Number.isSafeInteger(v.primary.unique_pairs) && Number(v.primary.unique_pairs) > 0
    && object(v.typed_template) && v.typed_template.calls === 0 && Number.isSafeInteger(v.typed_template.claims)
    && Number(v.typed_template.typed_supported_claims)+Number(v.typed_template.unclassified_claims) === v.typed_template.claims
}
