import { describe, expect, it } from 'vitest'
import { emptyReview, readReview, reviewCriteria, reviewExport, reviewKey } from './researchReview'

describe('unverified human research review', () => {
  it('starts pending and keeps cases and model versions apart', () => {
    expect(Object.values(readReview(null).answers)).toEqual(Array(5).fill('pending'))
    expect(readReview('{bad')).toEqual(emptyReview())
    expect(
      readReview(JSON.stringify({ reviewer: 'Name', notes: '', answers: { observation: 'approved' } })),
    ).toEqual(emptyReview())
    expect(reviewKey('case', 'old')).not.toBe(reviewKey('case', 'new'))
    expect(reviewKey('a', 'old')).not.toBe(reviewKey('b', 'old'))
  })
  it('never invents expert identity or semantic/legal accuracy', () => {
    const value = emptyReview()
    value.reviewer = 'Self-reported reviewer'
    for (const [id] of reviewCriteria) value.answers[id] = 'supported'
    expect(readReview(JSON.stringify(value))).toEqual(value)
    const result = reviewExport('case', 'sha', value)
    expect(result.status).toBe('self_reported_form_complete')
    expect(result.expert_identity_verified).toBe(false)
    expect(result.semantic_accuracy).toBeNull()
    expect(result.legal_accuracy).toBeNull()
    value.reviewer = '  '
    expect(reviewExport('case', 'sha', value).status).toBe('pending')
  })
})
