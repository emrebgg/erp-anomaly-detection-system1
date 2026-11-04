import type { CaseInput, ReviewResult } from '@/lib/procurement-legal'
import { validGeneration, type BatchGeneration } from '@/lib/generation'

type Row = Record<string, unknown>
export type BudgetScope = Row & { id: string; budget_owner_id: string; year: number; category: 'goods' | 'services' | 'works'; appropriations: Row[]; spending: Row[]; opinions: Row[] }
export type BudgetInput = { format: 'procurement_annual_budget_v1'; context: CaseInput['context']; provider: 'template' | 'ollama'; scopes: BudgetScope[] }
type Text = { id: string; text: string }
type Fact = { id: string; label: string; value: string; evidence_ids: string[] }
export type BudgetCheck = { id: string; budget_id: string; date: string; status: string; observation: string; missing_information: string[]; facts: Fact[]; threshold_bases: string[] }
export type BudgetEntry = { finding_id: string; budget_id: string; state: string; status: string; observation: string; facts: Fact[]; evidence_ids: string[]; selection_origin?: 'llm' | 'template' | 'not_eligible'; legal_verdict: 'not_determined';
  arguments: { id: string; source_id: string; law: string; article: string; norm_paraphrase: string; rule_connection: string; conditional_application: string; source_excerpts: Text[] }[];
  questions: Text[]; counterpoints: Text[]; selection: { argument_ids: string[]; fact_ids: string[]; question_ids: string[]; counterpoint_ids: string[]; stance: string } | null }
export type BudgetReview = { version: 'annual_procurement_budget_v1'; base_analysis_sha256: string; review_sha256: string; input: BudgetInput; input_sha256: string; rules_sha256: string;
  mode: string; attempts: number; generation?: BatchGeneration; legal_validation: false; semantic_validation: false; confirmed_violation_count: null;
  source: { version: string; effective_from: string; verified_through: string; documents: Record<string, { url: string }>; excerpts: Text[] };
  checks: BudgetCheck[]; entries: BudgetEntry[]; evidence: { id: string; table: string; record: Row }[]; limitations: string[] }
export type BudgetPreview = { input: BudgetInput; counts: { budgets: number; appropriations: number; spending: number; opinions: number }; persisted: false; llm_called: false }
export type ImportIssue = { sheet?: string | null; row?: number | null; field?: string | null; message: string }
export class BudgetImportError extends Error { issues: ImportIssue[]; constructor(message: string, issues: ImportIssue[] = []) { super(message); this.issues = issues } }
const object = (v: unknown): v is Row => !!v && typeof v === 'object' && !Array.isArray(v)
const strings = (v: Row, keys: string[]) => keys.every(k => typeof v[k] === 'string')
const list = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
const texts = (v: unknown): v is Text[] => Array.isArray(v) && v.every(x => object(x) && strings(x, ['id', 'text']))
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const unique = (rows: { id: string }[]) => new Set(rows.map(r => r.id)).size === rows.length

export function isBudgetInput(v: unknown): v is BudgetInput {
  return object(v) && v.format === 'procurement_annual_budget_v1' && ['template', 'ollama'].includes(String(v.provider))
    && object(v.context) && strings(v.context, ['country', 'institution_type', 'procurement_scope', 'scope_reference', 'audit_date', 'data_origin'])
    && Array.isArray(v.scopes) && v.scopes.length > 0 && v.scopes.length <= 40 && v.scopes.every(s => object(s)
      && strings(s, ['id', 'budget_owner_id', 'category', 'budget_holder_confirmed', 'budget_kind', 'scope_reference', 'standard_regime', 'limit_location', 'location_reference', 'calculation_basis_reference'])
      && ['goods', 'services', 'works'].includes(String(s.category)) && Number.isSafeInteger(s.year)
      && ['appropriations_complete', 'spending_complete', 'opinions_complete'].every(k => typeof s[k] === 'boolean')
      && Array.isArray(s.appropriations) && s.appropriations.length <= 100 && s.appropriations.every(r => object(r) && strings(r, ['id', 'effective_date', 'amount', 'reference']) && typeof r.start_of_day_confirmed === 'boolean')
      && Array.isArray(s.spending) && s.spending.length <= 1000 && s.spending.every(r => object(r) && strings(r, ['id', 'budget_owner_id', 'category', 'spending_date', 'amount', 'currency', 'procedure', 'purpose', 'status', 'vat_basis', 'reference'])
        && (r.representation_kind === undefined || ['accommodation', 'travel', 'subsistence', 'other', 'unknown'].includes(String(r.representation_kind)))
        && (r.representation_reference === undefined || typeof r.representation_reference === 'string' && r.representation_reference.length <= 500))
      && Array.isArray(s.opinions) && s.opinions.length <= 100 && s.opinions.every(r => object(r) && strings(r, ['id', 'budget_owner_id', 'category', 'decision_date', 'status', 'authority', 'scope_matches', 'reference', 'scope_reference', 'timing_reference']) && Number.isSafeInteger(r.year)))
}

export function getBudgetReview(result: ReviewResult): BudgetReview | undefined {
  const raw = result as unknown as Row; const v = raw.budget_review
  if (!object(v) || v.version !== 'annual_procurement_budget_v1' || !isBudgetInput(v.input)
    || v.base_analysis_sha256 !== result.analysis_sha256 || !hash(v.review_sha256) || !hash(v.input_sha256) || !hash(v.rules_sha256)
    || !['template', 'no_eligible_basis', 'llm_selection', 'llm_partial', 'fallback'].includes(String(v.mode))
    || !Number.isSafeInteger(v.attempts) || Number(v.attempts) < 0 || v.legal_validation !== false || v.semantic_validation !== false || v.confirmed_violation_count !== null
    || !validGeneration(v, 'annual_budget_batches_v1') || !Array.isArray(v.evidence) || !Array.isArray(v.checks) || !Array.isArray(v.entries)
    || !object(v.source) || !strings(v.source, ['version', 'effective_from', 'verified_through']) || !object(v.source.documents)
    || !Object.values(v.source.documents).every(d => object(d) && typeof d.url === 'string' && /^https:\/\/(www\.kik\.gov\.tr|dosyalar\.kik\.gov\.tr|cdn\.tbmm\.gov\.tr)\//.test(d.url))
    || !texts(v.source.excerpts) || !list(v.limitations)) return
  const evidence = v.evidence
  if (!evidence.every(e => object(e) && strings(e, ['id', 'table']) && object(e.record)) || !unique(evidence as { id: string }[])) return
  const ids = new Set(evidence.map(e => String((e as Row).id)))
  const facts = (rows: unknown): rows is Fact[] => Array.isArray(rows) && rows.every(f => object(f) && strings(f, ['id', 'label', 'value']) && list(f.evidence_ids) && f.evidence_ids.every(id => ids.has(id)))
  if (!v.checks.every(c => object(c) && strings(c, ['id', 'budget_id', 'date', 'status', 'observation']) && ['review_candidate', 'insufficient_evidence', 'no_signal', 'excluded'].includes(String(c.status)) && list(c.missing_information) && list(c.threshold_bases) && facts(c.facts))) return
  const originals = v.source.excerpts
  for (const entry of v.entries) {
    if (!object(entry) || !strings(entry, ['finding_id', 'budget_id', 'state', 'status', 'observation']) || entry.legal_verdict !== 'not_determined'
      || !['conditional_concern', 'insufficient_basis'].includes(String(entry.state)) || !facts(entry.facts) || !list(entry.evidence_ids) || !entry.evidence_ids.every(id => ids.has(id))
      || !texts(entry.questions) || !texts(entry.counterpoints) || !Array.isArray(entry.arguments)
      || !entry.arguments.every(a => object(a) && strings(a, ['id', 'source_id', 'law', 'article', 'norm_paraphrase', 'rule_connection', 'conditional_application'])
        && ['TR-4734-62I', 'TR-62I-TEBLIG'].includes(String(a.source_id)) && texts(a.source_excerpts) && a.source_excerpts.every(e => originals.some(x => x.id === e.id && x.text === e.text)))) return
    if (entry.selection !== null) {
      const selected = entry.selection
      if (!object(selected) || !['argument_ids', 'fact_ids', 'question_ids', 'counterpoint_ids'].every(k => list(selected[k]))) return
      for (const [key, collection] of [['argument_ids', 'arguments'], ['fact_ids', 'facts'], ['question_ids', 'questions'], ['counterpoint_ids', 'counterpoints']]) {
        const allowed = new Set((entry[collection] as { id: string }[]).map(x => x.id)); const chosen = selected[key] as string[]
        if (new Set(chosen).size !== chosen.length || chosen.some(id => !allowed.has(id))) return
      }
      if ((selected.fact_ids as string[]).length !== entry.facts.length) return
    }
  }
  return v as unknown as BudgetReview
}

export async function previewBudgetFile(file: File, signal?: AbortSignal): Promise<BudgetPreview> {
  const form = new FormData(); form.append('file', file)
  const response = await fetch('/api/operator/budgets/import-preview', { method: 'POST', body: form, signal })
  const data: unknown = await response.json()
  if (!response.ok) {
    const detail = object(data) ? data.detail : undefined
    if (object(detail) && typeof detail.message === 'string') throw new BudgetImportError(detail.message, Array.isArray(detail.issues) ? detail.issues as ImportIssue[] : [])
    throw new BudgetImportError(typeof detail === 'string' ? detail : 'Dosya okunamadı.')
  }
  if (!object(data) || !isBudgetInput(data.input) || !object(data.counts) || data.persisted !== false || data.llm_called !== false) throw new BudgetImportError('Aktarım sonucu doğrulanamadı.')
  return data as unknown as BudgetPreview
}

export type BudgetDraft = { input?: BudgetInput; result?: ReviewResult; fileName: string; savedId?: string }
let draft: BudgetDraft = { fileName: '' }
export const getBudgetDraft = () => draft
export const keepBudgetDraft = (value: BudgetDraft) => { draft = value }
export const forgetBudgetSaved = (id: string) => { if (draft.savedId === id) draft = { ...draft, savedId: undefined } }
