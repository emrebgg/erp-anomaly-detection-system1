import type { EvidencePack, Tier } from '@/lib/api/focus'

const pct = new Intl.NumberFormat('tr-TR', { style: 'percent', maximumFractionDigits: 1, minimumFractionDigits: 1 })
const num = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2, minimumFractionDigits: 2 })
const int = new Intl.NumberFormat('tr-TR')

export const f = {
  pct: (v: number) => pct.format(v),
  num: (v: number) => num.format(v),
  int: (v: number) => int.format(v),
  signed: (v: number) => (v > 0 ? '+' : v < 0 ? '−' : '') + num.format(Math.abs(v)),
  money: (v: number) => `${num.format(v)} €`,
  range: ([a, b]: [number, number]) => `${pct.format(a)} – ${pct.format(b)}`,
  /** Probability with enough digits to stay non-zero: %0,012 rather than %0,0. */
  prob: (v: number) => {
    if (v >= 0.001 && v <= 0.999) return pct.format(v)
    const options = v < 0.001 ? { maximumSignificantDigits: 2 } : { maximumFractionDigits: 3 }
    return new Intl.NumberFormat('tr-TR', { style: 'percent', ...options }).format(v)
  },
}

export const sigmoid = (x: number) => 1 / (1 + Math.exp(-x))
export const logit = (p: number) => Math.log(p / (1 - p))

export const tierLabel: Record<Tier, string> = {
  high: 'Yüksek güvenli uyarı',
  review: 'İnceleme kuyruğu',
  none: 'Uyarı yok',
}

export interface Step {
  id: string
  label: string
  start: number
  end: number
  kind: 'base' | 'up' | 'down' | 'other' | 'total'
  detail?: string
}

/**
 * Turns an additive TreeSHAP explanation into waterfall steps in log-odds.
 * The last step equals the ensemble score because bias + all contributions
 * reproduce it exactly (checked server-side).
 */
export function waterfall(pack: EvidencePack): Step[] {
  const steps: Step[] = [
    { id: 'base', label: 'Genel taban risk', start: pack.decision.bias, end: pack.decision.bias, kind: 'base', detail: 'Bilgi yokken her işlemin taşıdığı risk' },
  ]
  let at = pack.decision.bias
  for (const factor of pack.factors) {
    steps.push({
      id: factor.id,
      label: factor.label,
      start: at,
      end: at + factor.contribution,
      kind: factor.contribution >= 0 ? 'up' : 'down',
      detail: `${factor.value_text} · ${factor.comparison}`,
    })
    at += factor.contribution
  }
  steps.push({ id: 'other', label: 'Diğer etkenlerin toplamı', start: at, end: at + pack.other_contribution, kind: 'other' })
  at += pack.other_contribution
  steps.push({ id: 'total', label: 'İşlemin skoru', start: pack.decision.bias, end: at, kind: 'total' })
  return steps
}

export const issueText: Record<string, string> = {
  unknown_evidence: 'Pakette olmayan ya da metinle uyuşmayan kanıt',
  direction_mismatch: 'Etki yönü kanıttaki katkıyla çelişiyor',
  unsupported_number: 'Kanıtta bulunmayan sayı',
  unknown_feature: 'Kanıtta olmayan anonim bileşen',
  invented_meaning: 'Veride olmayan anlam (anonim bileşen ya da kart/kullanıcı geçmişi)',
  definite_verdict: 'Kesin sahtecilik hükmü',
  tier_mismatch: 'Uyarı kademesi yanlış adlandırılmış',
  missing_top_factor: 'En güçlü etken atlanmış',
  unsupported_attribution: 'Tutar, etken olmadığı halde neden gösterilmiş',
  speculative_mechanism: 'Veriden çıkarılamayan sahtecilik yöntemi',
  schema: 'Biçim hatası',
}
