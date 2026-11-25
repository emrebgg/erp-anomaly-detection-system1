export const reviewCriteria = [
  ['observation', 'Gözlem kaynak kaydıyla uyuşuyor mu?'],
  ['numbers', 'Sayısal gerekçe yeniden hesaplanabiliyor mu?'],
  ['law', 'Mevzuat kapsamı ve işlem tarihi uygun mu?'],
  ['limits', 'Alternatif açıklama ve belirsizlik korunmuş mu?'],
  ['verdict', 'Metin kesin hile veya ihlal hükmünden kaçınıyor mu?'],
] as const
export type ReviewAnswer = 'pending' | 'supported' | 'contradicted' | 'not_assessable'
export interface HumanReview {
  reviewer: string
  notes: string
  answers: Record<string, ReviewAnswer>
}
export const emptyReview = (): HumanReview => ({
  reviewer: '',
  notes: '',
  answers: Object.fromEntries(reviewCriteria.map(([id]) => [id, 'pending'])),
})
export const reviewKey = (id: string, hash: string) => `cerno.research-review.v5:${id}:${hash}`
export function readReview(raw: string | null): HumanReview {
  try {
    const value = JSON.parse(raw ?? 'null')
    const allowed = ['pending', 'supported', 'contradicted', 'not_assessable']
    if (
      value &&
      typeof value.reviewer === 'string' &&
      typeof value.notes === 'string' &&
      reviewCriteria.every(([id]) => allowed.includes(value.answers?.[id]))
    )
      return {
        reviewer: value.reviewer,
        notes: value.notes,
        answers: Object.fromEntries(reviewCriteria.map(([id]) => [id, value.answers[id]])),
      }
  } catch {
    /* Missing or old browser data starts an unreviewed form. */
  }
  return emptyReview()
}
export function reviewExport(id: string, hash: string, review: HumanReview) {
  const complete =
    !!review.reviewer.trim() && reviewCriteria.every(([key]) => review.answers[key] !== 'pending')
  return {
    version: 'human_review_form_v5',
    case_id: id,
    analysis_sha256: hash,
    ...review,
    status: complete ? 'self_reported_form_complete' : 'pending',
    expert_identity_verified: false,
    semantic_accuracy: null,
    legal_accuracy: null,
  }
}
