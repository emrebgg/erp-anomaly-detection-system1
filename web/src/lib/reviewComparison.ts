import { availability, GRADES, SIGNALS, type Assessment, type Packet } from './reviewPacket'

export const ASSESSMENT_FIELDS: { key: keyof Assessment; label: string; dict: Record<string, string> }[] = [
  { key: 'operational_signal', label: 'İşlem işareti', dict: SIGNALS },
  { key: 'legal_relevance', label: 'Mevzuat ilişkisi', dict: SIGNALS },
  { key: 'grounded_explanation', label: 'Otomatik gerekçe', dict: GRADES },
  { key: 'model_selection', label: 'Model seçimi', dict: GRADES },
  { key: 'model_draft', label: 'Model taslağı', dict: GRADES },
]
const CLEAR = new Set(['supported', 'not_supported', 'correct', 'partially_correct', 'incorrect'])

export function comparePackets(a?: Packet, b?: Packet, verifiedA = false, verifiedB = false) {
  const ar = a?.evidence.case_reference, br = b?.evidence.case_reference
  const sameCase = !!ar && !!br && ['saved_case_id', 'snapshot_sha256', 'analysis_sha256', 'engine_sha256'].every(k => ar[k as keyof typeof ar] === br[k as keyof typeof br])
  const sameMode = !!a && !!b && a.mode === b.mode
  const comparable = sameCase && sameMode && verifiedA && verifiedB
  const titles = new Map((a?.analysis?.targets ?? b?.analysis?.targets ?? []).map(t => [t.id, t.title]))
  const map = (p?: Packet) => new Map<string, Assessment>(p ? [['case', p.review.case_assessment], ...p.review.findings.map(f => [f.target_id!, f] as [string, Assessment])] : [])
  const ma = map(a), mb = map(b)
  const rows = comparable ? [...new Set([...ma.keys(), ...mb.keys()])].map(id => {
    const x = ma.get(id), y = mb.get(id)
    const av = availability(a!, id)
    const required = ['operational_signal', 'legal_relevance', ...(av.explanation ? ['grounded_explanation'] : []), ...(av.model ? ['model_selection'] : []), ...(av.draft ? ['model_draft'] : [])] as (keyof Assessment)[]
    const basis = (v?: Assessment) => JSON.stringify({ records: [...(v?.record_ids ?? [])].sort(), sources: [...(v?.source_ids ?? [])].sort() })
    return { id, title: id === 'case' ? 'İncelemenin bütünü' : titles.get(id) ?? id, x, y,
      diff: ASSESSMENT_FIELDS.some(f => CLEAR.has(x?.[f.key] as string) && CLEAR.has(y?.[f.key] as string) && x?.[f.key] !== y?.[f.key]),
      missing: required.some(k => [x?.[k], y?.[k]].some(v => !v || v === 'uncertain' || v === 'not_assessed')),
      basis: basis(x) !== basis(y) }
  }) : []
  let n = 0, same = 0
  for (const r of rows) for (const f of ASSESSMENT_FIELDS) {
    const x = r.x?.[f.key] as string | null, y = r.y?.[f.key] as string | null
    if (x && y && CLEAR.has(x) && CLEAR.has(y)) { n++; if (x === y) same++ }
  }
  return { sameCase, sameMode, comparable, rows, agreement: { n, same, pct: n ? Math.round(same / n * 100) : null } }
}
