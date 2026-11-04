export type BatchGeneration = {
  version: 'bounded_batches_v1' | 'annual_budget_batches_v1'; policy_sha256: string; eligible_findings: number; model_findings: number;
  template_findings: number; post_attempts: number; max_posts: number; max_seconds: number;
  batches: { batch_id: number; finding_ids: string[]; status: 'selected' | 'fallback' | 'skipped'; attempts: number; failure_code: string | null }[];
}
export type GenerationValue = { mode: string; generation?: BatchGeneration; llm_role?: string }
export type GenerationEntry = { finding_id: string; selection_origin?: 'llm' | 'template' | 'not_eligible' }
const object = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)
const count = (value: unknown): value is number => Number.isSafeInteger(value) && Number(value) >= 0

export function validGeneration(value: Record<string, unknown>, version: BatchGeneration['version'] = 'bounded_batches_v1'): boolean {
  if (value.generation === undefined) return value.mode !== 'llm_partial'
  const g = value.generation
  if (!object(g) || g.version !== version || typeof g.policy_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(g.policy_sha256)
    || !['eligible_findings', 'model_findings', 'template_findings', 'post_attempts', 'max_posts', 'max_seconds'].every(k => count(g[k]))
    || !Array.isArray(g.batches) || !g.batches.length || !Array.isArray(value.entries)) return false
  const ids = new Set<string>(), selected = new Set<string>(); let posts = 0
  for (const [index, row] of g.batches.entries()) {
    if (!object(row) || row.batch_id !== index + 1 || !Array.isArray(row.finding_ids) || !row.finding_ids.length
      || !row.finding_ids.every(id => typeof id === 'string') || !['selected', 'fallback', 'skipped'].includes(String(row.status))
      || !count(row.attempts) || row.attempts > 1) return false
    posts += row.attempts
    if (row.status === 'selected' && (row.attempts !== 1 || row.failure_code !== null)) return false
    if (row.status !== 'selected' && (typeof row.failure_code !== 'string' || !row.failure_code)) return false
    if (row.status === 'skipped' && row.attempts !== 0) return false
    for (const id of row.finding_ids) {
      if (ids.has(id)) return false
      ids.add(id); if (row.status === 'selected') selected.add(id)
    }
  }
  if (ids.size !== g.eligible_findings || selected.size !== g.model_findings || ids.size - selected.size !== g.template_findings
    || posts !== g.post_attempts || posts !== value.attempts || posts > Number(g.max_posts)) return false
  const mode = selected.size === ids.size ? 'llm_selection' : selected.size ? 'llm_partial' : 'fallback'
  if (value.mode !== mode) return false
  const entryIds = new Set<string>()
  if (!value.entries.every(entry => {
    if (!object(entry) || typeof entry.finding_id !== 'string' || entryIds.has(entry.finding_id)) return false
    entryIds.add(entry.finding_id)
    return entry.selection_origin === (selected.has(entry.finding_id) ? 'llm' : ids.has(entry.finding_id) ? 'template' : 'not_eligible')
  })) return false
  return [...ids].every(id => entryIds.has(id))
}

export function modelSelected(value: GenerationValue, entry: GenerationEntry): boolean {
  return value.generation ? entry.selection_origin === 'llm' : value.mode === 'llm_selection'
}
