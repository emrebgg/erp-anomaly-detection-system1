import { canonicalDraftJSON } from '@/lib/model-rationales'
import type { ReviewResult } from '@/lib/procurement-legal'
import { verifyRetrieval, type RagMatch, type RagResult } from '@/lib/procurement-rag'

export const RAG_DRAFT_VERSION = 'procurement_rag_rationales_v2' as const
export const RAG_DRAFT_VERSIONS = ['procurement_rag_rationales_v1', RAG_DRAFT_VERSION] as const
export type RagDraftVersion = typeof RAG_DRAFT_VERSIONS[number]
export type RagProse = { case_summary: string; connections: { explanation: string; fact_ids: string[]; source_ids: string[] }[]; question_ids: string[] }
export type RagPacket = { version: string; analysis_sha256: string; finding_id: string; abstention_reason: string | null;
  control?: string; operation?: string; transaction_dates?: string[]; facts?: ReviewResult['facts']; records?: ReviewResult['evidence'];
  questions?: { id: string; text: string }[]; sources?: (RagMatch & { transaction_dates: string[] })[]; retrievals?: RagResult[]; [key: string]: unknown }
export type RagAttempt = { finding_id: string; packet: RagPacket; packet_sha256: string; profile: 'standard' | 'memory_saver';
  request: { model: string; messages: { role: string; content: string }[]; [key: string]: unknown } | null; request_sha256: string | null;
  generated_at: string; status: 'llm_draft' | 'abstained' | 'provider_unavailable' | 'rejected'; failure_code: string | null; attempts: number;
  model_identity: { provider: string; model: string; model_digest: string } | null;
  response: { model: string; done: boolean; done_reason: string } | null; raw_reply: string | null; reply_sha256: string | null; output: RagProse | null }
export type RagBundle = { version: RagDraftVersion; analysis_sha256: string; policy_sha256: string; bundle_sha256: string;
  legal_validation: false; semantic_validation: false; model_origin_authenticated: false; attempts: RagAttempt[] }
const object = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const text = (v: unknown): v is string => typeof v === 'string' && v.length > 0
const same = (a: unknown, b: unknown) => canonicalDraftJSON(a) === canonicalDraftJSON(b)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(text)
const isRagVersion = (v: unknown): v is RagDraftVersion => RAG_DRAFT_VERSIONS.includes(v as RagDraftVersion)
const retrievalVersion = (version: RagDraftVersion) => version === RAG_DRAFT_VERSIONS[0] ? 'procurement_rag_retrieval_v1' as const : 'procurement_rag_retrieval_v2' as const
const MODEL = 'gemma4:12b-it-q4_K_M'

export function isRagBundle(v: unknown, result: ReviewResult): v is RagBundle {
  if (!object(v) || !isRagVersion(v.version) || v.analysis_sha256 !== result.analysis_sha256
    || !hash(v.policy_sha256) || !hash(v.bundle_sha256) || v.legal_validation !== false || v.semantic_validation !== false || v.model_origin_authenticated !== false
    || !Array.isArray(v.attempts) || !v.attempts.length || v.attempts.length > 32) return false
  const version = v.version, expectedRetrieval = retrievalVersion(version)
  for (const row of v.attempts) {
    if (!object(row) || !object(row.packet) || !hash(row.packet_sha256) || !text(row.generated_at)
      || !['standard', 'memory_saver'].includes(String(row.profile)) || !['llm_draft', 'abstained', 'provider_unavailable', 'rejected'].includes(String(row.status))) return false
    const finding = result.findings.find(f => f.id === row.finding_id)
    const packet = row.packet
    if (!finding || packet.version !== version || packet.finding_id !== finding.id || packet.analysis_sha256 !== result.analysis_sha256) return false
    if (row.status === 'abstained') {
      if (!text(packet.abstention_reason) || row.failure_code !== packet.abstention_reason || row.request !== null || row.output !== null || row.attempts !== 0) return false
      continue
    }
    if (packet.abstention_reason !== null || packet.control !== finding.control || packet.observation !== finding.observation || !same(packet.context, result.context)
      || !same(packet.facts, result.facts.filter(f => finding.fact_ids.includes(f.id)))
      || !Array.isArray(packet.records) || !Array.isArray(packet.sources) || !packet.sources.length || !Array.isArray(packet.retrievals)
      || !packet.retrievals.every(r => object(r) && r.version === expectedRetrieval)
      || !strings(packet.transaction_dates) || !packet.transaction_dates.length || !object(row.request) || row.request.model !== MODEL
      || !hash(row.request_sha256) || !Array.isArray(row.request.messages) || row.request.messages.length !== 2) return false
    const eids = new Set(result.facts.filter(f => finding.fact_ids.includes(f.id)).flatMap(f => f.evidence_ids))
    if (!same(packet.records, result.evidence.filter(e => eids.has(e.id)))) return false
    const expectedQuestions = (finding.missing_information.length ? finding.missing_information : ['Hüküm koşulları ve kayıt bağlantıları asıl belgelerle doğrulanmalı.']).map((text, index) => ({ id: `Q${index+1}`, text }))
    if (!same(packet.questions, expectedQuestions)) return false
    const questionRows = expectedQuestions
    const sourceRows = packet.sources
    const { retrievals: _retrievals, ...modelContext } = packet
    const user = row.request.messages[1]
    if (!object(user) || user.role !== 'user' || user.content !== canonicalDraftJSON(modelContext)) return false
    if (row.status === 'llm_draft') {
      if (row.failure_code !== null || row.attempts !== 1 || !text(row.raw_reply) || !hash(row.reply_sha256)
        || !object(row.model_identity) || row.model_identity.provider !== 'ollama' || row.model_identity.model !== MODEL || !hash(row.model_identity.model_digest)
        || !object(row.response) || row.response.model !== MODEL || row.response.done !== true || row.response.done_reason !== 'stop'
        || !object(row.output) || !text(row.output.case_summary) || !Array.isArray(row.output.connections) || !row.output.connections.length
        || !strings(row.output.question_ids) || !row.output.question_ids.length
        || !row.output.question_ids.every(id => questionRows.some(q => q.id === id))) return false
      try { if (!same(JSON.parse(row.raw_reply), row.output)) return false } catch { return false }
      for (const connection of row.output.connections) {
        if (!object(connection) || !text(connection.explanation) || !strings(connection.fact_ids) || !connection.fact_ids.length
          || !connection.fact_ids.every(id => finding.fact_ids.includes(id)) || !strings(connection.source_ids) || !connection.source_ids.length
          || !connection.source_ids.every(id => sourceRows.some(s => object(s) && s.source_id === id))) return false
      }
    } else if (!text(row.failure_code) || row.output !== null || ![0, 1].includes(Number(row.attempts))) return false
  }
  return true
}

async function sha(text: string) {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('')
}
export async function verifyRagDigests(bundle: RagBundle, result: ReviewResult) {
  if (!isRagBundle(bundle, result)) throw Error('RAG açıklaması görüntülenen bulguyla eşleşmedi.')
  const { bundle_sha256, ...rest } = bundle
  if (await sha(canonicalDraftJSON(rest)) !== bundle_sha256) throw Error('RAG üretim kaydı eksik veya değişmiş.')
  const expectedRetrieval = retrievalVersion(bundle.version)
  for (const row of bundle.attempts) {
    if (await sha(canonicalDraftJSON(row.packet)) !== row.packet_sha256) throw Error('RAG kanıt paketi değişmiş.')
    if (row.request && await sha(canonicalDraftJSON(row.request)) !== row.request_sha256) throw Error('RAG model isteği değişmiş.')
    if (row.raw_reply !== null && row.failure_code !== 'response_size' && await sha(row.raw_reply) !== row.reply_sha256) throw Error('RAG ham yanıtı değişmiş.')
    const packet = row.packet
    if (row.status === 'abstained') continue
    const finding = result.findings.find(f => f.id === row.finding_id)!
    const dates = [...new Set(finding.legal_references.flatMap(ref => ref.applicability.transaction_dates))].sort()
    if (!same(packet.transaction_dates, dates) || packet.retrievals!.length !== dates.length) throw Error('RAG işlem tarihleri değişmiş.')
    for (const [index, retrieval] of packet.retrievals!.entries()) {
      if (retrieval.version !== expectedRetrieval) throw Error('RAG kaynak arama sürümü açıklama paketiyle eşleşmedi.')
      if (retrieval.request.transaction_date !== dates[index] || !same(retrieval.request.context, result.context)) throw Error('RAG getirim kapsamı değişmiş.')
      await verifyRetrieval(retrieval, retrieval.request, result.source_verification.registry_sha256, result.sources)
    }
    for (const source of packet.sources!) {
      if (!same(source.transaction_dates, dates) || !packet.retrievals!.every(r => r.matches.some(s => s.source_id === source.source_id && s.version_id === source.version_id
        && same(s.excerpts, source.excerpts)))) throw Error('RAG hükmü bütün işlem tarihlerini kapsamıyor.')
    }
  }
}

export function latestRag(bundle: RagBundle) {
  const selected = new Map<string, RagAttempt>()
  for (const row of bundle.attempts) {
    const old = selected.get(row.finding_id)
    if (!old || row.status === 'llm_draft' || old.status !== 'llm_draft') selected.set(row.finding_id, row)
  }
  return [...selected.values()]
}

export function isRagUpdate(next: ReviewResult, previous: ReviewResult, findingId: string) {
  if (!isRagBundle(next.rag_rationales, next) || next.review_session_id === previous.review_session_id || !next.review_session_id) return false
  const { rag_rationales: _old, review_session_id: _oldSession, ...oldBase } = previous
  const { rag_rationales: bundle, review_session_id: _newSession, ...newBase } = next
  const before = previous.rag_rationales?.attempts ?? []
  if (previous.rag_rationales && previous.rag_rationales.version !== bundle!.version) return false
  return same(oldBase, newBase) && bundle!.attempts.length === before.length + 1 && same(bundle!.attempts.slice(0, -1), before)
    && bundle!.attempts.at(-1)?.finding_id === findingId
}
