export const REPEAT_PROFILES = ['binary_catboost', 'multiclass_catboost', 'binary_hgb', 'multiclass_hgb', 'reference_v1_hgb'] as const
export const REPEAT_NAMES: Record<string, string> = { binary_catboost: 'Mükerrerliğe odaklanan CatBoost', multiclass_catboost: 'Çok sınıflı CatBoost', binary_hgb: 'Mükerrerliğe odaklanan HGB', multiclass_hgb: 'Çok sınıflı HGB', reference_v1_hgb: 'Önceki HGB referansı' }
type Interval = { mean: number; low: number; high: number; worlds: number }
export type RepeatSpecialist = {
  version: 'repeat_specialist_v1'; generated_at: string; unique_test_rows: number; unique_repeat_cases: number; training_rows: number
  synthetic: true; legal_validation: false; real_hospital_validated: false; expert_validated: false
  new_models: number; reused_models: number; new_feasible_models: number; test_worlds: number; training_seeds: number
  profiles: Record<string, { precision: number | null; recall: number; average_precision: number; feasible_runs: number; runs: number; normal_alarms_per_1000: number }>
  contrasts: Record<string, { average_precision: Interval; recall: Interval }>
  acceptance: { met: boolean; checks: Record<string, boolean>; production_promoted: false }
  budgets: Record<string, { share: number; precision: number; recall: number; reviewed_per_world: number }[]>
}
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const count = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)
const ratio = (v: unknown) => finite(v) && v >= 0 && v <= 1
const interval = (v: unknown) => object(v) && finite(v.mean) && finite(v.low) && finite(v.high) && v.low <= v.mean && v.mean <= v.high && v.worlds === 5

export function isRepeatSpecialist(v: unknown): v is RepeatSpecialist {
  if (!object(v) || v.version !== 'repeat_specialist_v1' || v.synthetic !== true || v.legal_validation !== false || v.real_hospital_validated !== false
    || v.expert_validated !== false || typeof v.generated_at !== 'string' || !Number.isFinite(Date.parse(v.generated_at))
    || v.new_models !== 6 || v.reused_models !== 9 || !count(v.new_feasible_models) || v.new_feasible_models > 6
    || v.test_worlds !== 5 || v.training_seeds !== 3 || v.unique_test_rows !== 250000 || v.unique_repeat_cases !== 750 || v.training_rows !== 360000
    || !object(v.profiles) || !object(v.contrasts) || !object(v.budgets) || !object(v.acceptance)
    || v.acceptance.production_promoted !== false || typeof v.acceptance.met !== 'boolean' || !object(v.acceptance.checks)
    || Object.keys(v.acceptance.checks).length !== 4 || !Object.values(v.acceptance.checks).every(c => typeof c === 'boolean')
    || v.acceptance.met !== Object.values(v.acceptance.checks).every(Boolean)) return false
  const profiles = v.profiles, budgets = v.budgets
  if (!REPEAT_PROFILES.every(name => {
    const m = profiles[name], b = budgets[name]
    return object(m) && (m.precision === null || ratio(m.precision)) && ratio(m.recall) && ratio(m.average_precision)
      && count(m.feasible_runs) && m.runs === 15 && m.feasible_runs <= 15 && m.feasible_runs % 5 === 0 && finite(m.normal_alarms_per_1000) && m.normal_alarms_per_1000 >= 0
      && Array.isArray(b) && b.length === 2 && b.every((r, i) => object(r) && r.share === [.01, .05][i]
        && ratio(r.precision) && ratio(r.recall) && r.reviewed_per_world === [500, 2500][i]
        && Math.abs((r.precision as number)-(r.recall as number)*.003/(r.share as number)) < 1e-9)
  })) return false
  const p = profiles as RepeatSpecialist['profiles']
  if ((p.binary_catboost.feasible_runs+p.binary_hgb.feasible_runs)/5 !== v.new_feasible_models) return false
  return ['catboost', 'hgb'].every(name => {
    const c = (v.contrasts as Record<string, unknown>)[name]
    return object(c) && interval(c.average_precision) && interval(c.recall)
      && Math.abs((c.average_precision as Interval).mean-(p[`binary_${name}`].average_precision-p[`multiclass_${name}`].average_precision)) < 1e-9
      && Math.abs((c.recall as Interval).mean-(p[`binary_${name}`].recall-p[`multiclass_${name}`].recall)) < 1e-9
  })
}
