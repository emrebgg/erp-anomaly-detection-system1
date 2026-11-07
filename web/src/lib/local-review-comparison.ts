import { contentDigest } from '@/lib/procurement-expert-packet'
import { parseExpertJSON, MAX_LOCAL_REVIEW_BYTES } from '@/lib/procurement-expert-review'
import { assessmentAvailability, localReviewProgress, validateLocalReviewPacket, type Assessment, type LocalReviewPacket } from '@/lib/local-review-packet'

export const COMPARISON_FIELDS = {
  operational_signal: 'İşlem işareti', legal_relevance: 'Mevzuat ilişkisi',
  grounded_explanation: 'Otomatik gerekçe', model_selection: 'Modelin yaptığı seçim', model_draft: 'Modelin yazdığı taslak',
} as const
export type RatingField = keyof typeof COMPARISON_FIELDS
export type PairState = 'agree' | 'disagree' | 'unresolved' | 'not_applicable'
type FieldPair = { left: string | null; right: string | null; state: PairState }
export type ComparedSection = {
  id: string; title: string; domain: string; ratings: Record<RatingField, FieldPair>;
  left: Assessment; right: Assessment; differing_record_ids: boolean; differing_source_ids: boolean; differing_external_references: boolean;
}
type Metric = { eligible: number; paired: number; agree: number; disagree: number; unresolved: number; not_applicable: number; observed_agreement: number | null }
export type ReviewComparison = {
  format: 'procurement_review_comparison_v1'; generated_at: string; mode: LocalReviewPacket['mode'];
  case_reference: LocalReviewPacket['evidence']['case_reference']; protected_sha256: string;
  inputs: { reviewer: LocalReviewPacket['review']['reviewer']; packet_sha256: string; progress: ReturnType<typeof localReviewProgress> }[];
  case_assessment: ComparedSection; findings: ComparedSection[]; metrics: Record<RatingField, Metric>;
  hash_algorithm: 'SHA-256'; hash_serialization: 'ECMAScript JSON.stringify UTF-8'; input_digest_scope: 'complete_parsed_packet';
  metric_policy: { method: 'unweighted_exact_agreement'; signal_labels: readonly string[]; grade_labels: readonly string[]; forms_may_be_incomplete: true };
  metric_unit: 'finding'; case_assessment_in_metrics: false; findings_are_independent_cases: false;
  adjudication: null; expert_validated: false; reviewer_identity_verified: false; selection_is_independent: false;
  source_authenticated: false; legal_accuracy: null; real_precision: null; real_recall: null; calls_llm: false; server_persisted: false;
  comparison_sha256: string;
}
const fields = Object.keys(COMPARISON_FIELDS) as RatingField[]
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
const sameSet = (a: string[], b: string[]) => same([...new Set(a)].sort(), [...new Set(b)].sort())
const nameKey = (name: string) => name.normalize('NFKC').trim().replace(/\s+/g, ' ').toLocaleLowerCase('tr-TR')
const signalLabels = ['supported', 'not_supported'], gradeLabels = ['correct', 'partially_correct', 'incorrect']
const decisive = (field: RatingField, value: unknown) => typeof value === 'string' && (field === 'operational_signal' || field === 'legal_relevance'
  ? signalLabels.includes(value) : gradeLabels.includes(value))

function section(packet: LocalReviewPacket, id: string, title: string, domain: string, left: Assessment, right: Assessment): ComparedSection {
  const available = assessmentAvailability(packet, id)
  const ratings = Object.fromEntries(fields.map(field => {
    const applicable = field === 'grounded_explanation' ? available.explanation : field === 'model_selection' ? available.model : field === 'model_draft' ? available.draft : true
    const a = left[field] ?? null, b = right[field] ?? null
    const state: PairState = !applicable ? 'not_applicable' : decisive(field, a) && decisive(field, b) ? a === b ? 'agree' : 'disagree' : 'unresolved'
    return [field, { left: a, right: b, state }]
  })) as ComparedSection['ratings']
  return { id, title, domain, ratings, left: structuredClone(left), right: structuredClone(right),
    differing_record_ids: !sameSet(left.record_ids, right.record_ids), differing_source_ids: !sameSet(left.source_ids, right.source_ids),
    differing_external_references: !sameSet(left.external_references, right.external_references) }
}

/** Compare declarations only. Neither agreement nor a different name proves correctness or independence. */
export async function compareLocalReviews(first: unknown, second: unknown): Promise<ReviewComparison> {
  const [a, b] = await Promise.all([validateLocalReviewPacket(first), validateLocalReviewPacket(second)])
  if (a.mode !== b.mode) throw Error('İki dosyanın görünümü aynı olmalı; yalnız kayıtlar ile otomatik sonuç dahil paketleri birlikte karşılaştırmayın.')
  if (a.integrity.protected_sha256 !== b.integrity.protected_sha256 || !same(a.evidence, b.evidence) || !same(a.analysis, b.analysis))
    throw Error('Dosyalar aynı kayıtlı incelemenin aynı kanıt ve sonuç sürümüne ait değil.')
  for (const packet of [a, b]) if (!Object.values(packet.review.reviewer).every(v => typeof v === 'string' && !!v.trim()))
    throw Error('Her dosyada incelemeci adı, görev/uzmanlık ve değerlendirme tarihi doldurulmalı.')
  if (nameKey(a.review.reviewer.name!) === nameKey(b.review.reviewer.name!)) throw Error('İki farklı incelemeci adı gerekir. Farklı adlar kimlik veya bağımsızlık doğrulaması değildir.')
  const findings = (a.analysis?.targets ?? []).map((target, i) => section(a, target.id, target.title, target.domain, a.review.findings[i], b.review.findings[i]))
  const metrics = Object.fromEntries(fields.map(field => {
    const states = findings.map(f => f.ratings[field].state), count = (state: PairState) => states.filter(s => s === state).length
    const agree = count('agree'), disagree = count('disagree'), paired = agree + disagree
    return [field, { eligible: findings.length - count('not_applicable'), paired, agree, disagree, unresolved: count('unresolved'),
      not_applicable: count('not_applicable'), observed_agreement: paired ? agree / paired : null }]
  })) as ReviewComparison['metrics']
  const inputs = await Promise.all([a, b].map(async p => ({ reviewer: structuredClone(p.review.reviewer), packet_sha256: await contentDigest(p), progress: localReviewProgress(p) })))
  const body = { format: 'procurement_review_comparison_v1' as const, generated_at: new Date().toISOString(), mode: a.mode,
    case_reference: structuredClone(a.evidence.case_reference), protected_sha256: a.integrity.protected_sha256, inputs,
    case_assessment: section(a, 'case', 'Dosyanın geneli', 'case', a.review.case_assessment, b.review.case_assessment), findings, metrics,
    hash_algorithm: 'SHA-256' as const, hash_serialization: 'ECMAScript JSON.stringify UTF-8' as const, input_digest_scope: 'complete_parsed_packet' as const,
    metric_policy: { method: 'unweighted_exact_agreement' as const, signal_labels: [...signalLabels], grade_labels: [...gradeLabels], forms_may_be_incomplete: true as const },
    metric_unit: 'finding' as const, case_assessment_in_metrics: false as const, findings_are_independent_cases: false as const,
    adjudication: null, expert_validated: false as const, reviewer_identity_verified: false as const, selection_is_independent: false as const,
    source_authenticated: false as const, legal_accuracy: null, real_precision: null, real_recall: null, calls_llm: false as const, server_persisted: false as const }
  const report: ReviewComparison = { ...body, comparison_sha256: await contentDigest(body) }
  comparisonJSON(report)
  return report
}

export function comparisonJSON(report: ReviewComparison) {
  const text = JSON.stringify(report, null, 2)
  parseExpertJSON(text, MAX_LOCAL_REVIEW_BYTES)
  return text
}
