import type { Context, Source } from '@/lib/procurement-legal'
import { canonicalDraftJSON } from '@/lib/model-rationales'

export const RAG_OPERATIONS = {
  unknown: 'İşlem türünü seçin', invoice: 'Fatura kimliği', payment: 'Kamu bütçesinden ödeme',
  goods_tender: 'İhale sonucu mal muayene ve kabulü', direct_22d: 'Doğrudan temin · 22/d',
  direct_22f: 'Tıbbi doğrudan temin · 22/f', procurement: 'Diğer kamu satın alma işlemi',
} as const
export type RagOperation = keyof typeof RAG_OPERATIONS
export type RagRequest = { query: string; context: Context; transaction_date: string; operation: RagOperation; limit: number }
export const RAG_RETRIEVAL_V1 = 'procurement_rag_retrieval_v1' as const
export const RAG_RETRIEVAL_VERSION = 'procurement_rag_retrieval_v2' as const
const NORMALIZER_SHA256 = '28f6ac97152f46318a67dc4bc79fcce52289974d14d90b1d67fa602c668caa00'
export type RagRetrievalVersion = typeof RAG_RETRIEVAL_V1 | typeof RAG_RETRIEVAL_VERSION
export type RagNormalization = { library: 'snowballstemmer'; version: '3.1.1'; algorithm: 'turkish';
  aliases: { 'sınır': 'limit' }; field_weights: { title: 3; body: 1; citation: 0.3 } }
const RAG_NORMALIZATION: RagNormalization = { library: 'snowballstemmer', version: '3.1.1', algorithm: 'turkish',
  aliases: { 'sınır': 'limit' }, field_weights: { title: 3, body: 1, citation: 0.3 } }
export type RagMatch = { source_id: string; law: string; article: string; title: string; url: string; mapping_limit: string;
  score: number; matched_terms: string[]; version_id: string;
  applicability: { eligibility: 'candidate'; temporal_status: 'verified'; transaction_dates: string[]; legal_conclusion_allowed: false };
  excerpts: { id: string; text: string; document_id: string; text_sha256: string; document_sha256: string; locator: unknown }[] }
type RagResultBase = { request: RagRequest; registry_sha256: string; status: 'retrieved' | 'abstained'; matches: RagMatch[];
  eligible_sources: number; ranked_sources: number; excluded: { source_id: string; reasons: string[] }[];
  legal_validation: false; semantic_validation: false; model_called: false; limitation: string; retrieval_sha256: string }
export type RagResult = (RagResultBase & { version: typeof RAG_RETRIEVAL_V1; method: 'bm25_words'; normalization?: never })
  | (RagResultBase & { version: typeof RAG_RETRIEVAL_VERSION; method: 'bm25_turkish_fields'; normalization: RagNormalization })

const object = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')
const same = (a: unknown, b: unknown) => canonicalDraftJSON(a) === canonicalDraftJSON(b)
async function sha(value: string) {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value))
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('')
}

function retrievalConfig(value: Record<string, unknown>) {
  if (value.version === RAG_RETRIEVAL_V1) return value.method === 'bm25_words' && !Object.hasOwn(value, 'normalization')
  return value.version === RAG_RETRIEVAL_VERSION && value.method === 'bm25_turkish_fields' && object(value.normalization) && same(value.normalization, RAG_NORMALIZATION)
}

export async function verifyRetrieval(value: unknown, request: RagRequest, registry: string, sources: Source[]): Promise<RagResult> {
  if (!object(value) || !retrievalConfig(value) || value.registry_sha256 !== registry
    || value.legal_validation !== false || value.semantic_validation !== false || value.model_called !== false
    || value.scope_basis !== 'user_declared_context_and_operation' || canonicalDraftJSON(value.request) !== canonicalDraftJSON(request)
    || !['retrieved', 'abstained'].includes(String(value.status)) || !Array.isArray(value.matches) || value.matches.length > request.limit
    || (value.status === 'retrieved') !== (value.matches.length > 0) || !Array.isArray(value.excluded)
    || !value.excluded.every(x => object(x) && typeof x.source_id === 'string' && strings(x.reasons))
    || !Number.isSafeInteger(value.eligible_sources) || Number(value.eligible_sources) < value.matches.length
    || !Number.isSafeInteger(value.ranked_sources) || Number(value.ranked_sources) < value.matches.length
    || typeof value.limitation !== 'string' || !hash(value.retrieval_sha256)) throw Error('Kaynak araması doğrulanamadı.')
  const ids = new Set<string>()
  for (const row of value.matches) {
    if (!object(row) || typeof row.source_id !== 'string' || ids.has(row.source_id)
      || !['law', 'article', 'title', 'mapping_limit', 'version_id'].every(k => typeof row[k] === 'string')
      || typeof row.url !== 'string' || !/^https:\/\/[^/]+\.gov\.tr\//.test(row.url)
      || typeof row.score !== 'number' || !Number.isFinite(row.score) || row.score <= 0 || !strings(row.matched_terms)
      || !object(row.applicability) || row.applicability.eligibility !== 'candidate' || row.applicability.temporal_status !== 'verified'
      || row.applicability.legal_conclusion_allowed !== false || canonicalDraftJSON(row.applicability.transaction_dates) !== canonicalDraftJSON([request.transaction_date])
      || !Array.isArray(row.excerpts) || !row.excerpts.length) throw Error('Getirilen hüküm kapsam ve tarihle eşleşmedi.')
    ids.add(row.source_id)
    const source = sources.find(s => s.id === row.source_id)
    const versions = source?.provision_versions?.filter(v => v.effective_from <= request.transaction_date && (!v.effective_to || request.transaction_date < v.effective_to))
    if (!source || source.source_integrity !== 'verified' || !versions || versions.length !== 1 || versions[0].version_id !== row.version_id
      || request.transaction_date > source.verified_through || request.transaction_date > versions[0].verified_through
      || row.law !== source.law || row.article !== source.article || row.title !== source.title || row.mapping_limit !== source.mapping_limit) throw Error('Getirilen hüküm kaynak kataloğuyla eşleşmedi.')
    for (const excerpt of row.excerpts) {
      if (!object(excerpt) || typeof excerpt.id !== 'string' || typeof excerpt.text !== 'string' || typeof excerpt.document_id !== 'string'
        || !hash(excerpt.text_sha256) || !hash(excerpt.document_sha256) || await sha(excerpt.text) !== excerpt.text_sha256) throw Error('Hüküm metninin bütünlüğü doğrulanamadı.')
      const known = source.source_excerpts.find(e => e.id === excerpt.id)
      if (!known || !known.verified || !versions[0].excerpt_ids.includes(known.id) || known.document_id !== excerpt.document_id
        || known.text !== excerpt.text || known.text_sha256 !== excerpt.text_sha256 || known.document_sha256 !== excerpt.document_sha256) throw Error('Alıntı, kayıtlı kaynak belgesine ait değil.')
    }
  }
  const { retrieval_sha256, ...body } = value
  if (await sha(canonicalDraftJSON(body)) !== retrieval_sha256) throw Error('Arama kaydı değişmiş veya eksik.')
  return value as unknown as RagResult
}

export async function verifyStandaloneRetrieval(value: unknown, request: RagRequest, registry: string, sources: Source[]) {
  if (!object(value) || value.version !== RAG_RETRIEVAL_VERSION || value.normalizer_sha256 !== NORMALIZER_SHA256) {
    throw Error('Kaynak aramasında kullanılan Türkçe bileşenin bütünlüğü doğrulanamadı.')
  }
  return verifyRetrieval(value, request, registry, sources)
}
