import { isReviewResult, type ReviewResult } from '@/lib/procurement-legal'

export type ExpertPacketMode = 'records_only' | 'reasoning_review'
export const MAX_EXPERT_PACKET_BYTES = 2 * 1024 * 1024
export const SIGNAL_RATINGS = { supported: 'Destekleniyor', not_supported: 'Desteklenmiyor', uncertain: 'Belirsiz', out_of_scope: 'Kapsam dışında' } as const
export const REASONING_RATINGS = { correct: 'Doğru', partially_correct: 'Kısmen doğru', incorrect: 'Yanlış', not_assessed: 'Değerlendirilmedi', not_available: 'LLM taslağı yok' } as const
export type HumanAssessment = {
  record_ids: string[]; topic: string | null; operational_signal: keyof typeof SIGNAL_RATINGS | null
  legal_relevance: keyof typeof SIGNAL_RATINGS | null; cited_source_ids: string[]
  llm_reasoning: keyof typeof REASONING_RATINGS | null; additional_evidence: string[]; notes: string | null
}
export type HumanReview = {
  reviewer: { name: string | null; qualification: string | null; reviewed_on: string | null }
  case_assessment: HumanAssessment; findings: (HumanAssessment & { finding_id: string })[]; adjudication: null
}
export async function contentDigest(value: unknown) {
  const bytes = new TextEncoder().encode(JSON.stringify(value))
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('')
}

export async function makeExpertPacket(result: ReviewResult, mode: ExpertPacketMode) {
  if (!isReviewResult(result) || !['records_only', 'reasoning_review'].includes(mode)) throw new Error('İnceleme sonucu doğrulanamadı; paketi hazırlamadan önce incelemeyi yenileyin.')
  const records = result.evidence.map(r => r.source_record ? {
    evidence_id: r.id, table: r.source_record.table, record_id: r.source_record.id,
    case_role: r.source_record.role === 'primary' ? 'primary' : 'context', fields: r.source_record.fields,
  } : { evidence_id: r.id, table: r.table, record_id: String(r.record.id), case_role: 'submitted', fields: r.record })
  const evidence = {
    case_reference: { case_sha256: result.case_sha256, analysis_sha256: result.analysis_sha256,
      engine_sha256: result.engine_sha256, registry_sha256: result.source_verification.registry_sha256 },
    context: result.context, records, reference_materials: result.sources,
    source_verification: result.source_verification,
    data_completeness: { declarations: result.data_completeness, independently_verified: false,
      note: 'Geçmişin ve getirilen belgelerin tamlığı ayrıca doğrulanmalıdır; boş alanlar belge yokluğu sayılmaz.' },
  }
  const analysis = mode === 'reasoning_review' ? { controls: result.controls, findings: result.findings,
    facts: result.facts, explanation: result.explanation, model_review: result.model_review ?? null } : null
  const blank = (): HumanAssessment => ({ record_ids: [], topic: null, operational_signal: null, legal_relevance: null,
    cited_source_ids: [], llm_reasoning: null, additional_evidence: [], notes: null })
  const review: HumanReview = { reviewer: { name: null, qualification: null, reviewed_on: null },
    case_assessment: blank(), findings: mode === 'reasoning_review'
      ? result.findings.map(f => ({ finding_id: f.id, ...blank() })) : [], adjudication: null }
  return {
    format: 'procurement_expert_packet_v1', generated_at: new Date().toISOString(), application_version: result.version,
    mode, model_outputs_hidden: mode === 'records_only', expert_validated: false,
    reviewer_identity_verified: false, selection_is_independent: false,
    legal_accuracy: null, real_precision: null, real_recall: null, export_calls_llm: false, server_persisted: false,
    purpose: mode === 'records_only' ? 'Model çıktısını görmeden kayıt ve kapsam değerlendirmesi' : 'Mevcut kontrol ve açıklama taslağının insan tarafından değerlendirilmesi',
    limits: ['Kayıt kullanıcı tarafından seçildi; seçimin model alarmına dayanmış olabileceği unutulmamalıdır.',
      'Model çıktısının gizlenmesi bağımsız kör sınama veya doğrulanmış uzman kimliği anlamına gelmez.',
      'Paket kaynak kayıtları içerebilir; paylaşmadan önce kurum bilgilerini ve erişim yetkisini kontrol edin.',
      'Doldurulan alanlar otomatik olarak gerçek etiket, hukuki karar veya model başarı ölçümü sayılmaz.'],
    integrity: { algorithm: 'SHA-256', serialization: 'ECMAScript JSON.stringify UTF-8', scope: 'evidence_and_optional_analysis',
      evidence_sha256: await contentDigest(evidence), analysis_snapshot_sha256: analysis ? await contentDigest(analysis) : null,
      authenticates_reviewer: false },
    evidence,
    ...(analysis ? { analysis } : {}),
    rubric: { operational_signal: ['supported', 'not_supported', 'uncertain', 'out_of_scope'],
      legal_relevance: ['supported', 'not_supported', 'uncertain', 'out_of_scope'],
      llm_reasoning: ['correct', 'partially_correct', 'incorrect', 'not_assessed', 'not_available'] },
    review,
  }
}

export type ExpertPacket = Awaited<ReturnType<typeof makeExpertPacket>>

export function expertPacketJSON(packet: ExpertPacket) {
  const text = JSON.stringify(packet, null, 2)
  if (new TextEncoder().encode(text).byteLength > MAX_EXPERT_PACKET_BYTES) throw new Error('Uzman dosyası en fazla 2 MiB olabilir. Notları veya ek belge açıklamalarını kısaltın.')
  return text
}
