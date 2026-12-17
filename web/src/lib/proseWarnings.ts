/**
 * Surface warnings for accepted local-model drafts, mirroring erp_audit/prose_audit.py (number + verdict checks).
 * The sealed validators stay unchanged; these only add a visible warning and never hide the draft.
 * No warning does not mean the draft is legally or semantically correct.
 */
export type ProseWarning = { code: 'number' | 'verdict' | 'unhedged'; excerpt: string }

export const PROSE_WARNING_TEXT: Record<ProseWarning['code'], string> = {
  number:
    'Binlik ayraçlı sayı Türkçede farklı okunur (ör. "20.000 gün" = yirmi bin gün); olgulardaki değerle karşılaştırın.',
  verdict: 'Kesin hukuki sonuç gibi okunan ifade; taslak hüküm veremez, yalnız inceleme adayıdır.',
  unhedged: 'Risk terimi ("ihlal", "aykırı", "kamu zararı", "usulsüz") çekincesiz kullanılmış.',
}

const L = '\\p{L}'
const OPENER = /^\s*Hükmün bütün koşulları asıl belgelerle doğrulanırsa,\s*/iu
const RISK = new RegExp(`(?<!${L})(?:ihlal|aykırı|kamu\\s+zarar|usulsüz|yolsuzluk)`, 'iu')
const CERTAIN = new RegExp(
  `(?<!${L})(?:açıktır|açıkça|açık\\s+bir\\s+şekilde|kesin${L}*|şüphesiz${L}*|tartışmasız${L}*|sabittir|ortadadır|kanıtlanmıştır|` +
    `ispatlanmıştır|tespit\\s+edilmiştir|saptanmıştır|belirlenmiştir|görülmektedir|anlaşılmaktadır|oluşmuştur|doğmuştur|` +
    `gerçekleşmiştir|teşkil\\s+(?:eder|etmektedir|etmiştir)|oluşturur|oluşturmaktadır|niteliğindedir|edilmiştir|etmiştir|` +
    `etmektedir|mevcuttur|vardır|bulunmaktadır|söz\\s+konusudur|aykırıdır|aykırılıktır|ihlaldir|usulsüzdür)(?!${L})`,
  'iu',
)
const HEDGE =
  /(?:olup\s+olmadığ|olmadığı|değerlendirilemez|söylenemez|sonucuna\s+varılamaz|tek\s+başına|doğrulan|teyit\s+edil|incelen|araştırıl|kontrol\s+edil|belgelerle|belge\s+ile|iddia|şüphe|ihtimal|olası|muhtemel|olabil|abilir|ebilir|hâlinde|halinde|takdirde|durumunda|eğer|ise(?!\p{L})|şayet|gerekir|gerekmektedir|gerektir|aranmalı|kanıtlanmalı|netleştiril|riskini|riski|değil)/iu
const GROUPED =
  /(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?!\d|[.,]\d)(\s*(?:gün|hafta|aylık|ay(?!\p{L})|yıl|saat|dakika))?/giu

export function proseWarnings(text: string | null | undefined): ProseWarning[] {
  if (!text) return []
  const out: ProseWarning[] = []
  for (const m of text.matchAll(GROUPED)) {
    // Only a count with a time unit is flagged here; amounts with thousand separators are normal Turkish.
    if (m[2])
      out.push({
        code: 'number',
        excerpt: text.slice(Math.max(0, (m.index ?? 0) - 20), (m.index ?? 0) + m[0].length).trim(),
      })
  }
  for (const part of text.split(/\n+/)) {
    for (const sentence of part.replace(OPENER, '').split(/(?<=[.!?])\s+/)) {
      if (!RISK.test(sentence) || HEDGE.test(sentence)) continue
      out.push({
        code: CERTAIN.test(sentence) ? 'verdict' : 'unhedged',
        excerpt: sentence.trim().slice(0, 240),
      })
    }
  }
  return out
}
