import { isCaseInput, PROCUREMENT_VERSION, type CaseInput } from '@/lib/procurement-legal'

export type ScenarioReport = {
  version: string; kind: string; cases: number; generated_at: string; code_sha256: string; registry_sha256: string
  expert_validated: false; independent_holdout: false; real_hospital_performance: false; legal_validation: false
  operational_controls: { checks: number; passed: number }; legal_reference_policy: { checks: number; passed: number }
  llm_reasoning: { measured: false; legal_accuracy: null }
}
export type Demonstration = {
  id: string; title: string; question: string; control: string; source_id: string; changed_field: string
  variants: [{ label: string; input: CaseInput }, { label: string; input: CaseInput }]
}
export type Demonstrations = {
  version: string; kind: 'developer_controlled_demonstrations'; synthetic: true; independent_holdout: false
  expert_validated: false; legal_validation: false; calls_llm: false; items: Demonstration[]
}

const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const count = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
const counts = (v: unknown) => object(v) && count(v.checks) && count(v.passed) && v.passed <= v.checks

export function isScenarioReport(v: unknown): v is ScenarioReport {
  return object(v) && v.version === PROCUREMENT_VERSION && v.kind === 'developer_synthetic_regression'
    && count(v.cases) && v.cases > 0 && typeof v.generated_at === 'string' && Number.isFinite(Date.parse(v.generated_at))
    && hash(v.code_sha256) && hash(v.registry_sha256) && v.expert_validated === false && v.independent_holdout === false
    && v.real_hospital_performance === false && v.legal_validation === false && counts(v.operational_controls)
    && counts(v.legal_reference_policy) && object(v.llm_reasoning) && v.llm_reasoning.measured === false && v.llm_reasoning.legal_accuracy === null
}

const pairFields: Record<string, { field: string; control: string; source: string }> = {
  completeness: { field: 'receipts_complete', control: 'acceptance_before_payment', source: 'TR-5018-33' },
  'transaction-date': { field: 'orders[0].date', control: 'direct_22d_limit', source: 'TR-LIMIT-22D' },
  scope: { field: 'context.procurement_scope', control: 'direct_22d_limit', source: 'TR-LIMIT-22D' },
  'medical-basis': { field: 'orders[0].medical_category', control: 'medical_22f_basis', source: 'TR-4734-22F' },
}

// Comparing canonical inputs also prevents a supposedly single-condition demo
// from silently changing suppliers, amounts or provider settings.
function changedPaths(a: unknown, b: unknown, path = ''): string[] {
  if (JSON.stringify(a) === JSON.stringify(b)) return []
  if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.flatMap((v, i) => changedPaths(v, b[i], `${path}[${i}]`))
  if (object(a) && object(b)) return [...new Set([...Object.keys(a), ...Object.keys(b)])].flatMap(k => changedPaths(a[k], b[k], path ? `${path}.${k}` : k))
  return [path]
}

export function isDemonstrations(v: unknown): v is Demonstrations {
  if (!object(v) || v.version !== PROCUREMENT_VERSION || v.kind !== 'developer_controlled_demonstrations'
    || v.synthetic !== true || v.independent_holdout !== false || v.expert_validated !== false
    || v.legal_validation !== false || v.calls_llm !== false || !Array.isArray(v.items) || v.items.length !== 4) return false
  const ids = new Set<string>()
  return v.items.every(d => {
    if (!object(d) || typeof d.id !== 'string' || !Object.hasOwn(pairFields, d.id) || ids.has(d.id)) return false
    ids.add(d.id)
    const spec = pairFields[d.id]
    if (typeof d.title !== 'string' || typeof d.question !== 'string' || d.control !== spec.control || d.source_id !== spec.source || d.changed_field !== spec.field
      || !Array.isArray(d.variants) || d.variants.length !== 2 || !d.variants.every(v => object(v) && typeof v.label === 'string'
        && isCaseInput(v.input) && v.input.provider === 'template' && v.input.context.data_origin === 'synthetic_demo' && v.input.model_case === undefined)) return false
    const changes = changedPaths(d.variants[0].input, d.variants[1].input)
    return changes.length === 1 && changes[0] === spec.field
  })
}
