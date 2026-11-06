import type { ReviewResult } from '@/lib/procurement-legal'

export const DRAFT_SECTIONS = { main: 'Satın alma', tender: 'İhale bildirimi', contract: 'Sözleşme uygulaması', budget: 'Yıllık alım sınırı' } as const
export type DraftSection = keyof typeof DRAFT_SECTIONS
export const DRAFT_VERSION = 'procurement_model_drafts_v4' as const
export const GEMMA_DRAFT_VERSION = 'procurement_model_drafts_v3' as const
export const PROVISION_DRAFT_VERSION = 'procurement_model_drafts_v2' as const
export const LEGACY_DRAFT_VERSION = 'procurement_model_drafts_v1' as const
type DraftVersion = typeof DRAFT_VERSION | typeof GEMMA_DRAFT_VERSION | typeof PROVISION_DRAFT_VERSION | typeof LEGACY_DRAFT_VERSION
const REFERENCE_TOKEN = '[[DAYANAK]]'
const CONDITIONAL_PREFIX = 'Belirtilen koşulların tamamı asıl belgelerle doğrulanırsa, [[DAYANAK]] uyarınca '
const CONTEXT_PREFIX = '[[DAYANAK]] bu bulguda yalnız kimlik/bağlam sağlar; '
type Row = Record<string, unknown>
type Item = { id: string; text: string }
export type DraftPacket = { analysis_sha256: string; section: DraftSection; finding_id: string; argument_id?: string; control?: string; state: 'conditional_concern' | 'context_only'; observation: string;
  facts: { id: string; label: string; value: string }[]; arguments: { id: string; source_id: string; law: string; article: string; state: string; norm_paraphrase: string; rule_connection: string; conditional_application: string; official_texts: Item[] }[];
  questions: Item[]; counterpoints: Item[]; legal_verdict_allowed: false }
export type DraftBody = { case_summary: string; rule_application: string; uncertainty: string; fact_ids: string[]; argument_ids: string[]; question_ids: string[]; counterpoint_ids: string[] }
export type DraftAttempt = { section: DraftSection; finding_id: string; argument_id?: string; packet_sha256: string; request: { model: string; messages: { role: string; content: string }[]; [key: string]: unknown }; request_sha256: string;
  generated_at: string; mode: 'llm_draft' | 'fallback'; attempts: 0 | 1; body: DraftBody | null; failure_code: string | null; raw_reply: string | null; reply_sha256: string | null; reply_truncated: boolean; response_complete: boolean;
  telemetry: { model_digest: string; input_tokens: number | null; output_tokens: number | null } | null }
export type ModelRationales = { version: DraftVersion; analysis_sha256: string; policy_sha256: string; attempts: DraftAttempt[];
  legal_validation: false; semantic_validation: false; model_origin_authenticated: false; citation_validation_only: true; bundle_sha256: string }
export type DraftTarget = { key: string; section: DraftSection; finding_id: string; argument_id?: string; label: string; packet: DraftPacket }
export const draftAttemptKey = (a: Pick<DraftAttempt, 'section' | 'finding_id' | 'argument_id'>) => `${a.section}:${a.finding_id}${a.argument_id ? ':'+a.argument_id : ''}`

const object = (v: unknown): v is Row => !!v && typeof v === 'object' && !Array.isArray(v)
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const text = (v: unknown): v is string => typeof v === 'string'
const exact = (v: Row, keys: string[]) => Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k))
const items = (v: unknown): v is Item[] => Array.isArray(v) && v.length > 0 && v.every(x => object(x) && text(x.id) && text(x.text))
const fieldNames = { main: 'legal_reasoning', tender: 'tender_review', contract: 'contract_review', budget: 'budget_review' } as const
export function canonicalDraftJSON(value: unknown, depth = 0): string {
  if (depth > 16) throw Error('Gerekçe verisi çok iç içe.')
  if (Array.isArray(value)) return '[' + value.map(v => canonicalDraftJSON(v, depth + 1)).join(',') + ']'
  if (object(value)) return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + canonicalDraftJSON(value[k], depth + 1)).join(',') + '}'
  return JSON.stringify(value)
}
const same = (a: unknown, b: unknown) => canonicalDraftJSON(a) === canonicalDraftJSON(b)
export function boundDraftText(text: string, packet: DraftPacket) {
  const argument = packet.arguments[0]
  return packet.argument_id ? text.replace(REFERENCE_TOKEN, `${argument.law} · ${argument.article}`) : text
}

export function draftTargets(result: ReviewResult, version: DraftVersion = DRAFT_VERSION): DraftTarget[] {
  const output: DraftTarget[] = [], raw = result as unknown as Row
  for (const [section, field] of Object.entries(fieldNames) as [DraftSection, typeof fieldNames[DraftSection]][]) {
    const dossier = raw[field]
    if (!object(dossier) || !Array.isArray(dossier.entries)) continue
    for (const entry of dossier.entries) {
      if (!object(entry) || !text(entry.finding_id) || !text(entry.observation) || !['conditional_concern', 'context_only'].includes(String(entry.state))
        || !Array.isArray(entry.facts) || !entry.facts.length || !entry.facts.every(f => object(f) && text(f.id) && text(f.label) && text(f.value))
        || !Array.isArray(entry.arguments) || !items(entry.questions) || !items(entry.counterpoints)) continue
      const arguments_: DraftPacket['arguments'] = []
      for (const a of entry.arguments) {
        if (!object(a) || !['conditional_concern','context_only'].includes(String(a.state))
          || !['id','source_id','law','article','norm_paraphrase','rule_connection','conditional_application'].every(k => text(a[k])) || !Array.isArray(a.source_excerpts)) continue
        if (section === 'main' && (!object(a.applicability) || a.applicability.eligibility !== 'candidate' || a.applicability.temporal_status !== 'verified')) continue
        const excerpts = a.source_excerpts.filter((e): e is Row & Item => object(e) && e.verified === true && text(e.id) && text(e.text)).map(e => ({ id: e.id, text: e.text }))
        if (!excerpts.length) continue
        arguments_.push({ id: String(a.id), source_id: String(a.source_id), law: String(a.law), article: String(a.article), state: String(a.state), norm_paraphrase: String(a.norm_paraphrase), rule_connection: String(a.rule_connection), conditional_application: String(a.conditional_application), official_texts: excerpts })
      }
      if (!arguments_.length) continue
      const packet: DraftPacket = { analysis_sha256: result.analysis_sha256, section, finding_id: entry.finding_id, state: entry.state as DraftPacket['state'], observation: entry.observation,
        facts: entry.facts.map(f => ({ id: f.id, label: f.label, value: f.value })), arguments: arguments_, questions: entry.questions.map(q => ({ id: q.id, text: q.text })), counterpoints: entry.counterpoints.map(q => ({ id: q.id, text: q.text })), legal_verdict_allowed: false }
      if (version === LEGACY_DRAFT_VERSION) {
        output.push({ key: `${section}:${entry.finding_id}`, section, finding_id: entry.finding_id, label: `${DRAFT_SECTIONS[section]} · ${entry.observation}`, packet })
      } else if (text(entry.control)) {
        for (const argument of arguments_) output.push({ key: `${section}:${entry.finding_id}:${argument.id}`, section, finding_id: entry.finding_id, argument_id: argument.id,
          label: `${DRAFT_SECTIONS[section]} · ${argument.law} · ${argument.article} · ${entry.observation}`,
          packet: { ...packet, argument_id: argument.id, control: entry.control, state: argument.state as DraftPacket['state'], arguments: [argument] } })
      }
    }
  }
  return output
}

function validBody(value: unknown, packet: DraftPacket, version: DraftVersion): value is DraftBody {
  if (!object(value) || !exact(value, ['case_summary','rule_application','uncertainty','fact_ids','argument_ids','question_ids','counterpoint_ids'])) return false
  for (const [key, low, high] of [['case_summary',30,600],['rule_application',40,900],['uncertainty',30,600]] as const) {
    const t = value[key]
    if (!text(t) || t.length < low || t.length > high || t !== t.trim() || t.includes(String.fromCharCode(0)) || /[\p{N}<>]|https?:\/\/|www\.|\b(?:TRY|USD|EUR|GBP)\b/iu.test(t)
      || /kesin(?:likle)?\s+(?:olarak\s+)?(?:aykır|ihlal|suç|hukuka uygun)|ihlal\s+(?:edilmiştir|edilmektedir|oluşturur|oluşturmaktadır|vardır|kanıtlanmıştır|kesinleşmiştir)|(?:mevzuata|hukuka|kanuna)\s+(?:aykırıdır|uygundur)|kamu\s+zararı\s+(?:oluşmuştur|kanıtlanmıştır)|suçludur/iu.test(t)) return false
  }
  for (const [field, collection] of [['fact_ids','facts'],['argument_ids','arguments'],['question_ids','questions'],['counterpoint_ids','counterpoints']] as const) {
    const ids = value[field], allowed = new Set(packet[collection].map(x => x.id))
    if (!Array.isArray(ids) || !ids.length || !ids.every(id => text(id) && allowed.has(id)) || new Set(ids).size !== ids.length
      || field === 'fact_ids' && ids.length !== allowed.size || ['question_ids','counterpoint_ids'].includes(field) && ids.length > 3) return false
    const expected = packet[collection].slice(0, ['question_ids','counterpoint_ids'].includes(field) ? 3 : undefined).map(x => x.id)
    if (!same(ids, expected)) return false
  }
  const selected = packet.arguments.filter(a => (value.argument_ids as string[]).includes(a.id))
  const concern = selected.some(a => a.state === 'conditional_concern'), application = String(value.rule_application).toLocaleLowerCase('tr-TR')
  if (version !== LEGACY_DRAFT_VERSION) {
    const normalized = ['case_summary','rule_application','uncertainty'].map(key => String(value[key]).toLocaleLowerCase('tr-TR'))
    if (String(value.rule_application).split(REFERENCE_TOKEN).length !== 2 || ['case_summary','uncertainty'].some(k=>String(value[k]).includes(REFERENCE_TOKEN))) return false
    if (normalized.some(t => /(?<![\p{L}\p{N}_])m\.|\bmadde\s+(?:[ıiuü]n|nin|nın)\b/u.test(t))) return false
    if (normalized.some(t => /\b(?:kanun|yönetmelik|kararname|tüzük|yönerge|genelge)/u.test(t))) return false
    const source = selected[0]?.source_id
    if (version === DRAFT_VERSION || version === GEMMA_DRAFT_VERSION) {
      if (['case_summary','rule_application','uncertainty'].some(key => !/[.!?]$/.test(String(value[key])) || String(value[key]).endsWith('...'))) return false
      if (normalized.some(t => /%|\byüzde\b/u.test(t))) return false
      if (packet.section === 'budget' && normalized.some(t => /ortalama\s+ödenek|ödenek\s+oran/u.test(t))) return false
      if (source === 'TR-4734-22F' && normalized.some(t => /karşılaması\s+durumundaki\s+aykır|karşılaması\s+halinde\s+aykır|alım[ıi][^.;!?]{0,60}\bmümkün\s+hale\s+gelebilir/u.test(t))) return false
    }
    if (version === DRAFT_VERSION) {
      if (source === 'TR-4734-22F' && concern && packet.control === 'medical_22f_basis'
        && /arasındaki\s+uyum\s+kayıt\s+tutarsızlı/u.test(normalized[0])) return false
      if (source === 'TR-4735-24' && !application.includes('ayrıl')
        && /idareye\s+külfet\s+oluşturmaması\s+(?:şart|koşul)/u.test(application)) return false
    }
    if (['TR-5018-33','TR-5018-71'].includes(source) && ['payment_repeat','acceptance_before_payment'].includes(String(packet.control))
      && /dışlanma(?:dı|mış|yan|zsa|ma)/u.test(application)) return false
    if (source === 'TR-4734-22F' && normalized.some(t => /örtüşmemektedir|kapsam\s+dışındadır|kapsama\s+girmez|kapsamında\s+değildir/u.test(t))) return false
  }
  return concern ? String(value.rule_application).startsWith(version !== LEGACY_DRAFT_VERSION ? CONDITIONAL_PREFIX : 'Asıl belgelerle doğrulanırsa, ') : !/aykır|ihlal|suç|kamu zararı/iu.test(application) && (version === LEGACY_DRAFT_VERSION || String(value.rule_application).startsWith(CONTEXT_PREFIX))
}

export function isModelRationales(value: unknown, result: ReviewResult): value is ModelRationales {
  try {
    if (!object(value) || !exact(value, ['version','analysis_sha256','policy_sha256','attempts','legal_validation','semantic_validation','model_origin_authenticated','citation_validation_only','bundle_sha256'])
      || ![DRAFT_VERSION,GEMMA_DRAFT_VERSION,PROVISION_DRAFT_VERSION,LEGACY_DRAFT_VERSION].includes(value.version as DraftVersion) || value.analysis_sha256 !== result.analysis_sha256 || !hash(value.policy_sha256) || !hash(value.bundle_sha256)
      || value.legal_validation !== false || value.semantic_validation !== false || value.model_origin_authenticated !== false || value.citation_validation_only !== true
      || !Array.isArray(value.attempts) || !value.attempts.length || value.attempts.length > 64) return false
    const version = value.version as DraftVersion, targets = draftTargets(result, version)
    return value.attempts.every(a => {
      if (!object(a) || !exact(a, ['section','finding_id',...(version !== LEGACY_DRAFT_VERSION ? ['argument_id'] : []),'packet_sha256','request','request_sha256','generated_at','mode','attempts','body','failure_code','raw_reply','reply_sha256','reply_truncated','response_complete','telemetry'])
        || version !== LEGACY_DRAFT_VERSION && !text(a.argument_id)
        || !hash(a.packet_sha256) || !hash(a.request_sha256) || !text(a.generated_at) || !Number.isFinite(Date.parse(a.generated_at)) || !/(Z|\+00:00)$/.test(a.generated_at)
        || ![0,1].includes(Number(a.attempts)) || typeof a.attempts !== 'number' || typeof a.reply_truncated !== 'boolean' || typeof a.response_complete !== 'boolean'
        || !['llm_draft','fallback'].includes(String(a.mode)) || !object(a.request) || !text(a.request.model) || !Array.isArray(a.request.messages) || a.request.messages.length !== 2) return false
      const target = targets.find(t => t.section === a.section && t.finding_id === a.finding_id && t.argument_id === a.argument_id)
      if (!target || !a.request.messages.every(m => object(m) && text(m.content)) || a.request.messages[0].role !== 'system' || a.request.messages[1].role !== 'user'
        || a.request.messages[1].content.length > 32 * 1024 || !same(JSON.parse(a.request.messages[1].content), target.packet)) return false
      if (a.telemetry !== null && (!object(a.telemetry) || !hash(a.telemetry.model_digest) || !['input_tokens','output_tokens'].every(k => a.telemetry && object(a.telemetry) && (a.telemetry[k] === null || Number.isSafeInteger(a.telemetry[k]) && Number(a.telemetry[k]) >= 0)))) return false
      if (a.mode === 'llm_draft') return a.attempts === 1 && object(a.telemetry) && a.reply_truncated === false && a.response_complete === true && a.failure_code === null && text(a.raw_reply) && a.raw_reply.length <= 12000 && hash(a.reply_sha256)
        && validBody(a.body, target.packet, version) && same(JSON.parse(a.raw_reply), Object.fromEntries(['case_summary','rule_application','uncertainty'].map(k => [k, (a.body as unknown as Row)[k]])))
      if (a.body !== null || !text(a.failure_code)) return false
      return a.raw_reply === null ? a.reply_sha256 === null && a.reply_truncated === false && a.response_complete === false && ['provider_unavailable','provider_error','response_shape'].includes(a.failure_code)
        : a.attempts === 1 && text(a.raw_reply) && a.raw_reply.length <= 12000 && hash(a.reply_sha256)
    })
  } catch { return false }
}

async function sha(value: string) {
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value)))].map(x => x.toString(16).padStart(2,'0')).join('')
}
export async function verifyDraftDigests(value: ModelRationales, result: ReviewResult): Promise<boolean> {
  if (!isModelRationales(value, result)) return false
  const { bundle_sha256, ...rest } = value
  if (await sha(canonicalDraftJSON(rest)) !== bundle_sha256) return false
  const targets = draftTargets(result, value.version)
  return (await Promise.all(value.attempts.map(async a => {
    const target = targets.find(t => t.section === a.section && t.finding_id === a.finding_id && t.argument_id === a.argument_id)!
    return await sha(canonicalDraftJSON(target.packet)) === a.packet_sha256 && await sha(canonicalDraftJSON(a.request)) === a.request_sha256
      && (a.raw_reply === null || a.reply_truncated || await sha(a.raw_reply) === a.reply_sha256)
  }))).every(Boolean)
}

export function latestDrafts(bundle: ModelRationales): DraftAttempt[] {
  const selected = new Map<string, DraftAttempt>()
  for (const a of bundle.attempts) { const key = draftAttemptKey(a); if (!selected.has(key) || a.mode === 'llm_draft' || selected.get(key)!.mode !== 'llm_draft') selected.set(key, a) }
  return [...selected.values()]
}

export function isDraftUpdate(next: unknown, before: ReviewResult, section: DraftSection, findingId: string, argumentId: string): next is ReviewResult & { model_rationales: ModelRationales } {
  if (!object(next) || typeof next.review_session_id !== 'string' || next.review_session_id === before.review_session_id || !/^[a-f0-9-]{36}$/.test(next.review_session_id)) return false
  const raw = before as unknown as Row
  if (!Object.keys(next).every(k => k in raw || ['review_session_id','model_rationales'].includes(k))
    || !Object.keys(raw).filter(k => !['review_session_id','model_rationales'].includes(k)).every(k => same(raw[k], next[k]))) return false
  if (!isModelRationales(next.model_rationales, before) || next.model_rationales.version !== DRAFT_VERSION) return false
  const old = before.model_rationales?.attempts ?? [], current = next.model_rationales.attempts
  return current.length === old.length + 1 && old.every((a, i) => same(a, current[i])) && current.at(-1)!.section === section && current.at(-1)!.finding_id === findingId && current.at(-1)!.argument_id === argumentId
}
