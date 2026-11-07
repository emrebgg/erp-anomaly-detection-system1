import { getPaymentReview } from '@/lib/payment-review'
import { getContractReview } from '@/lib/contract-review'
import { getBudgetReview, forgetBudgetSaved } from '@/lib/budget-review'
import { forgetReviewSessionForCase } from '@/lib/local-review-session'
import { isCaseInput, isReviewResult, type CaseInput, type ReviewResult } from '@/lib/procurement-legal'
import { isLegalReasoning } from '@/lib/procurement-reasoning'
import { getTenderReview } from '@/lib/tender-review'

export const CASE_STATUS = { open: 'Açık', in_review: 'İnceleniyor', awaiting_documents: 'Belge bekleniyor', closed: 'Kapatıldı' } as const
export type CaseStatus = keyof typeof CASE_STATUS
export type ExecutionPreference = { memorySaver: boolean; onChange: (value: boolean) => void }
export type LocalCase = { id: string; title: string; status: CaseStatus; notes: string; actor: string; revision: number; created_at: string; updated_at: string; snapshot_sha256: string; origin: 'local' | 'backup' }
export type CaseDetail = LocalCase & { snapshot: { input: CaseInput; result: ReviewResult; app_version: string }; history: { revision: number; kind: string; actor: string; at: string; details: Record<string, unknown> }[]; current_compatible?: boolean }
export type CaseList = { items: LocalCase[]; total: number; counts: Record<CaseStatus, number> }
export type LocalHealth = { app_id: string; version: string; local_only: true; sources: { ready: boolean; verified_documents: number; total_documents: number }; storage_path: string; saved_cases: number; model_required: false; legal_validation: false; max_import_bytes: number }
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
export const uuid = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(v)
export function isLocalCase(v: unknown): v is LocalCase {
  return object(v) && uuid(v.id) && typeof v.title === 'string' && !!v.title && v.title.length <= 180
    && typeof v.status === 'string' && Object.hasOwn(CASE_STATUS, v.status) && typeof v.notes === 'string' && v.notes.length <= 4000
    && typeof v.actor === 'string' && Number.isSafeInteger(v.revision) && Number(v.revision) > 0
    && typeof v.created_at === 'string' && Number.isFinite(Date.parse(v.created_at)) && typeof v.updated_at === 'string' && Number.isFinite(Date.parse(v.updated_at))
    && typeof v.snapshot_sha256 === 'string' && /^[a-f0-9]{64}$/.test(v.snapshot_sha256) && ['local', 'backup'].includes(String(v.origin))
}
export function isCaseDetail(v: unknown): v is CaseDetail {
  if (!isLocalCase(v)) return false
  const raw = v as unknown as Record<string, unknown>
  const snapshot = raw.snapshot, history = raw.history
  return object(snapshot) && isCaseInput(snapshot.input) && isReviewResult(snapshot.result)
    && (!('legal_reasoning' in snapshot.result) || isLegalReasoning(snapshot.result.legal_reasoning, snapshot.result))
    && (!('tender_review' in snapshot.result) || !!getTenderReview(snapshot.result))
    && (!('contract_review' in snapshot.result) || !!getContractReview(snapshot.result))
    && (!('payment_review' in snapshot.result) || !!getPaymentReview(snapshot.result))
    && (!('budget_review' in snapshot.result) || !!getBudgetReview(snapshot.result))
    && Array.isArray(history) && history.length === v.revision && history.every((e: unknown, i: number) => object(e) && e.revision === i+1 && typeof e.actor === 'string' && typeof e.at === 'string' && object(e.details))
}
export function isCaseList(v: unknown): v is CaseList {
  return object(v) && Array.isArray(v.items) && v.items.every(isLocalCase) && Number.isSafeInteger(v.total) && Number(v.total) >= v.items.length
    && object(v.counts) && Object.keys(CASE_STATUS).every(k => Number.isSafeInteger((v.counts as Record<string, unknown>)[k]) && Number((v.counts as Record<string, unknown>)[k]) >= 0)
}
export async function localRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    let message = 'İşlem tamamlanamadı. Bağlantıyı kontrol edip yeniden deneyin.'
    try { const value: unknown = await response.json(); if (object(value) && typeof value.detail === 'string') message = value.detail } catch { /* Keep the useful local message. */ }
    throw new Error(message)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
export const jsonRequest = (method: string, value: unknown): RequestInit => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(value) })

// Unsaved work survives in-app navigation, but never writes records to browser storage.
export type LocalDraft = { key: string; input: CaseInput; result?: ReviewResult; selected: string; fileName: string; savedId?: string; processInput?:import('@/lib/process-review').ProcessOptions }
let draft: LocalDraft | undefined
export const getLocalDraft = () => draft
export const keepLocalDraft = (value: LocalDraft) => { draft = value }
export const forgetDeletedDraft = (id: string) => { if (draft?.savedId === id) draft = undefined; forgetBudgetSaved(id); forgetReviewSessionForCase(id) }
export function clearLocalDraft() {
  if (draft && !draft.savedId && [draft.input.orders, draft.input.invoices, draft.input.payments, draft.input.receipts, draft.input.order_lines ?? [], draft.input.invoice_lines ?? [], draft.input.receipt_lines ?? []].some(t => t.length)
    && !window.confirm('Kaydedilmemiş inceleme yerine yeni bir dosya açılsın mı?')) return false
  draft = undefined; return true
}
