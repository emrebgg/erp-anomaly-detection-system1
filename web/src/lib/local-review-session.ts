import type { LocalReviewPacket } from '@/lib/local-review-packet'
import type { CaseDetail } from '@/lib/local-workspace'

export type ReviewSession = { packet: LocalReviewPacket; expectedCase?: CaseDetail; dirty: boolean }
let session: ReviewSession | undefined
export const getReviewSession = () => session
export const keepReviewSession = (value: ReviewSession) => { session = value }
export const forgetReviewSessionForCase = (id: string) => { if (session?.packet.evidence.case_reference.saved_case_id === id) session = undefined }
