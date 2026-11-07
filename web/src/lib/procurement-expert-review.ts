import { makeExpertPacket, contentDigest, MAX_EXPERT_PACKET_BYTES, SIGNAL_RATINGS, REASONING_RATINGS, type ExpertPacket, type HumanAssessment, type HumanReview } from '@/lib/procurement-expert-packet'
import type { ReviewResult } from '@/lib/procurement-legal'

export { MAX_EXPERT_PACKET_BYTES } from '@/lib/procurement-expert-packet'
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
const exactKeys = (v: Record<string, unknown>, keys: string[]) => Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k))
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
const nullableText = (v: unknown, max: number): v is string | null => v === null || (typeof v === 'string' && v.length <= max)
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const choice = (v: unknown, values: object) => v === null || (typeof v === 'string' && Object.hasOwn(values, v))
function fail(message: string): never { throw new Error(message) }

export function istanbulToday() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date())
  const part = (type: string) => parts.find(p => p.type === type)!.value
  return `${part('year')}-${part('month')}-${part('day')}`
}

function calendarDay(value: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value
}

/** Check JSON grammar and duplicate decoded keys before native JSON.parse.
 * Bounded files, depth and value counts keep uploaded JSON inexpensive to inspect.
 * Input is never evaluated as code or merged into an application object.
 */
export const MAX_LOCAL_REVIEW_BYTES = 8 * 1024 * 1024
export function parseExpertJSON(text: string, maxBytes = MAX_EXPERT_PACKET_BYTES): unknown {
  if (maxBytes !== MAX_EXPERT_PACKET_BYTES && maxBytes !== MAX_LOCAL_REVIEW_BYTES) fail('Dosya boyutu sınırı geçersiz.')
  if (new TextEncoder().encode(text).byteLength > maxBytes) fail(`Uzman dosyası en fazla ${maxBytes / 1024 / 1024} MiB olabilir.`)
  const input = text.replace(/^\uFEFF/, '')
  let index = 0, values = 0
  const whitespace = () => { while (/[\x20\t\r\n]/.test(input[index] ?? '') && index < input.length) index++ }
  function stringToken(): string {
    const start = index++
    while (index < input.length) {
      const c = input[index++]
      if (c === '\\') { index++; continue }
      if (c === '"') return JSON.parse(input.slice(start, index)) as string
    }
    return fail('Uzman dosyasında tamamlanmamış metin var.')
  }
  function value(depth: number) {
    if (depth > 48 || ++values > 100_000) fail('Dosyanın iç içe yapısı veya alan sayısı sınırı aşıyor.')
    whitespace(); const c = input[index]
    if (c === '"') { stringToken(); return }
    if (c === '{' || c === '[') {
      const closing = c === '{' ? '}' : ']', keys = new Set<string>()
      index++; whitespace()
      if (input[index] === closing) { index++; return }
      while (index < input.length) {
        if (c === '{') {
          if (input[index] !== '"') fail('Uzman dosyası geçerli JSON biçiminde değil.')
          const key = stringToken()
          if (keys.has(key)) fail('Dosyada yinelenen alan adları var; her alan için tek bir değer bırakın.')
          keys.add(key); whitespace()
          if (input[index++] !== ':') fail('Uzman dosyası geçerli JSON biçiminde değil.')
        }
        value(depth + 1); whitespace()
        if (input[index] === closing) { index++; return }
        if (input[index++] !== ',') fail('Uzman dosyası geçerli JSON biçiminde değil.')
        whitespace()
      }
      return fail('Uzman dosyası tamamlanmamış.')
    }
    for (const literal of ['true', 'false', 'null']) if (input.startsWith(literal, index)) { index += literal.length; return }
    const number = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(input.slice(index))
    if (!number || !Number.isFinite(Number(number[0]))) fail('Uzman dosyası geçersiz veya sonlu olmayan bir sayı içeriyor.')
    index += number![0].length
  }
  try {
    value(0); whitespace()
    if (index !== input.length) fail('JSON nesnesinden sonra beklenmeyen içerik var.')
    return JSON.parse(input) as unknown
  } catch (e) {
    if (e instanceof SyntaxError) return fail('Uzman dosyası geçerli JSON biçiminde değil.')
    throw e
  }
}

const assessmentKeys = ['record_ids', 'topic', 'operational_signal', 'legal_relevance', 'cited_source_ids', 'llm_reasoning', 'additional_evidence', 'notes']
function validIds(v: unknown, allowed: Set<string>): v is string[] {
  return Array.isArray(v) && v.length <= allowed.size && v.every(id => typeof id === 'string' && allowed.has(id)) && new Set(v).size === v.length
}

function validateHumanReview(value: unknown, expected: ExpertPacket): HumanReview {
  if (!object(value) || !exactKeys(value, ['reviewer', 'case_assessment', 'findings', 'adjudication'])
    || !object(value.reviewer) || !exactKeys(value.reviewer, ['name', 'qualification', 'reviewed_on'])
    || !nullableText(value.reviewer.name, 120) || !nullableText(value.reviewer.qualification, 400)
    || !nullableText(value.reviewer.reviewed_on, 10) || value.adjudication !== null) fail('İnsan değerlendirmesinin alanları geçersiz. Ad, nitelik ve tarih alanlarını kontrol edin; uzlaşma alanını boş bırakın.')
  const review = value as Record<string, unknown>, reviewer = review.reviewer as Record<string, unknown>
  if (reviewer.reviewed_on !== null && (!calendarDay(reviewer.reviewed_on as string) || (reviewer.reviewed_on as string) > istanbulToday())) fail('Değerlendirme tarihi geçerli bir gün olmalı ve bugünden sonra olmamalı.')
  const records = new Set(expected.evidence.records.map(r => r.evidence_id)), sources = new Set(expected.evidence.reference_materials.map(s => s.id))
  const llmAvailable = expected.mode === 'reasoning_review' && expected.analysis?.explanation.mode === 'llm_draft'
  function assessment(v: unknown, finding: boolean) {
    if (!object(v) || !exactKeys(v, [...assessmentKeys, ...(finding ? ['finding_id'] : [])])
      || !validIds(v.record_ids, records) || !validIds(v.cited_source_ids, sources)
      || !nullableText(v.topic, 200) || !nullableText(v.notes, 4000)
      || !choice(v.operational_signal, SIGNAL_RATINGS) || !choice(v.legal_relevance, SIGNAL_RATINGS)
      || !choice(v.llm_reasoning, REASONING_RATINGS) || !Array.isArray(v.additional_evidence)
      || v.additional_evidence.length > 20 || !v.additional_evidence.every(t => typeof t === 'string' && t.length > 0 && t.length <= 400)) fail('Değerlendirme değerleri veya kayıt/kaynak bağlantıları geçersiz. Yalnız pakette bulunan kimlikleri ve seçenekleri kullanın.')
    if (!llmAvailable && v.llm_reasoning !== null && v.llm_reasoning !== 'not_available' && v.llm_reasoning !== 'not_assessed') fail('Bu pakette LLM taslağı yok; LLM gerekçesi doğru veya yanlış olarak puanlanamaz.')
    if (llmAvailable && v.llm_reasoning === 'not_available') fail('Bu pakette LLM taslağı var; değerlendirilmediyse ilgili seçeneği kullanın.')
  }
  assessment(review.case_assessment, false)
  const expectedIds = new Set(expected.review.findings.map(f => f.finding_id))
  if (!Array.isArray(review.findings) || review.findings.length !== expectedIds.size) fail('İnsan değerlendirmesindeki bulgu listesi paketle eşleşmiyor.')
  const seen = new Set<string>()
  for (const finding of review.findings as unknown[]) {
    assessment(finding, true)
    const id = (finding as Record<string, unknown>).finding_id
    if (typeof id !== 'string' || !expectedIds.has(id) || seen.has(id)) fail('İnsan değerlendirmesinde bilinmeyen veya yinelenen bulgu var.')
    seen.add(id as string)
  }
  return structuredClone(value) as HumanReview
}

/** Match to the open result as well as checking internal content hashes.
 * A self-consistent, re-hashed file is not proof of origin or reviewer identity.
 */
export async function matchExpertPacket(value: unknown, result: ReviewResult): Promise<ExpertPacket> {
  if (!object(value) || !['records_only', 'reasoning_review'].includes(String(value.mode))) return fail('Bu dosya desteklenen bir uzman değerlendirme paketi değil.')
  if (new TextEncoder().encode(JSON.stringify(value, null, 2)).byteLength > MAX_EXPERT_PACKET_BYTES) return fail('Uzman dosyası en fazla 2 MiB olabilir. Notları veya ek belge açıklamalarını kısaltın.')
  const expected = await makeExpertPacket(result, value.mode as ExpertPacket['mode'])
  if (!exactKeys(value, Object.keys(expected)) || typeof value.generated_at !== 'string' || !Number.isFinite(Date.parse(value.generated_at))
    || new Date(value.generated_at).toISOString() !== value.generated_at) return fail('Paketin biçimi veya oluşturulma tarihi geçersiz.')
  for (const key of Object.keys(expected)) {
    if (!['generated_at', 'review', 'evidence', 'analysis', 'integrity'].includes(key) && !same(value[key], expected[key as keyof ExpertPacket])) return fail('Paketin sürümü, değerlendirme sınırları veya seçenekleri değiştirilmiş. Özgün paketi kullanın.')
  }
  if (!object(value.evidence) || !object(value.evidence.case_reference)) return fail('Paketin vaka bilgisi eksik.')
  const reference = value.evidence.case_reference
  if (reference.case_sha256 !== result.case_sha256) return fail('Bu paket başka bir vakaya ait; açık incelemeyle eşleşmiyor.')
  if (!same(reference, expected.evidence.case_reference)) return fail('Paket başka bir analiz, kod veya mevzuat sürümüne ait. Paketi özgün inceleme sonucu üzerinde açın.')
  if (!object(value.integrity) || !exactKeys(value.integrity, Object.keys(expected.integrity))
    || value.integrity.algorithm !== expected.integrity.algorithm || value.integrity.serialization !== expected.integrity.serialization
    || value.integrity.scope !== expected.integrity.scope || value.integrity.authenticates_reviewer !== false
    || !hash(value.integrity.evidence_sha256)) return fail('Paketin içerik özeti sözleşmesi geçersiz.')
  const evidenceHash = await contentDigest(value.evidence)
  if (evidenceHash !== value.integrity.evidence_sha256 || evidenceHash !== expected.integrity.evidence_sha256) return fail('Paketin kaynak kayıtları veya bağlamı mevcut incelemeyle eşleşmiyor; içerik değiştirilmiş olabilir.')
  if (expected.mode === 'reasoning_review') {
    if (!object(value.analysis) || !hash(value.integrity.analysis_snapshot_sha256)) return fail('Paketin açıklama görünümü veya özeti eksik.')
    const analysisHash = await contentDigest(value.analysis)
    if (analysisHash !== value.integrity.analysis_snapshot_sha256 || analysisHash !== expected.integrity.analysis_snapshot_sha256) return fail('Paketin kontrol veya açıklama görünümü mevcut sonuçtan farklı. Aynı inceleme çıktısını kullanın.')
  } else if (value.integrity.analysis_snapshot_sha256 !== null) return fail('Yalnız kayıt paketinde açıklama özeti bulunamaz.')
  const review = validateHumanReview(value.review, expected)
  return { ...expected, generated_at: value.generated_at, review }
}

export async function readExpertPacket(file: File, result: ReviewResult) {
  if (file.size > MAX_EXPERT_PACKET_BYTES) return fail('Uzman dosyası en fazla 2 MiB olabilir.')
  let text: string
  try { text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()) }
  catch { return fail('Dosya UTF-8 metin olarak okunamadı. JSON dosyasını UTF-8 biçiminde kaydedin.') }
  return matchExpertPacket(parseExpertJSON(text), result)
}

export function reviewProgress(packet: ExpertPacket) {
  const llmAvailable = packet.mode === 'reasoning_review' && packet.analysis?.explanation.mode === 'llm_draft'
  function missing(a: HumanAssessment) {
    const fields = []
    if (a.operational_signal === null) fields.push('işlem işareti')
    if (a.legal_relevance === null) fields.push('mevzuat ilişkisi')
    if (!a.notes?.trim()) fields.push('değerlendirme gerekçesi')
    if ([a.operational_signal, a.legal_relevance].some(v => v === 'supported' || v === 'not_supported') && !a.record_ids.length) fields.push('dayanak kaydı')
    if (a.legal_relevance === 'supported' && !a.cited_source_ids.length) fields.push('mevzuat kaynağı')
    if (llmAvailable && (a.llm_reasoning === null || a.llm_reasoning === 'not_assessed')) fields.push('LLM gerekçesi')
    return fields
  }
  const sections = [{ id: 'case', missing: missing(packet.review.case_assessment) }, ...packet.review.findings.map(f => ({ id: f.finding_id, missing: missing(f) }))]
  const identityComplete = Object.values(packet.review.reviewer).every(v => typeof v === 'string' && !!v.trim())
    && calendarDay(packet.review.reviewer.reviewed_on ?? '') && packet.review.reviewer.reviewed_on! <= istanbulToday()
  return { sections, completed: sections.filter(s => !s.missing.length).length, total: sections.length, identityComplete,
    complete: identityComplete && sections.every(s => !s.missing.length) }
}
