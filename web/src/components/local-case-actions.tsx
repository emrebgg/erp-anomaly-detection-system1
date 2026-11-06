import { getPaymentReview } from '@/lib/payment-review'
import { getContractReview } from '@/lib/contract-review'
import { getBudgetReview } from '@/lib/budget-review'
import { useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Save, Printer } from 'lucide-react'
import { getTenderReview } from '@/lib/tender-review'
import { Button } from '@/components/ui/button'
import { useApp } from '@/context/app-state'
import { isCaseDetail, jsonRequest, localRequest } from '@/lib/local-workspace'
import type { ReviewResult } from '@/lib/procurement-legal'

export function LocalCaseActions({ result, title, savedId, onSaved }: { result: ReviewResult; title: string; savedId?: string; onSaved: (id: string) => void }) {
  const { reviewer } = useApp()
  const [name, setName] = useState(title.slice(0, 180))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const displayedSession = useRef(result.review_session_id)
  useLayoutEffect(() => { displayedSession.current = result.review_session_id }, [result.review_session_id])
  async function save() {
    if (!name.trim() || busy) return
    setBusy(true); setError('')
    try {
      const value = await localRequest<{ case: unknown }>('/api/operator/cases', jsonRequest('POST', { session_id: result.review_session_id, expected_analysis_sha256: result.analysis_sha256, title: name.trim(), actor: reviewer || 'Yerel kullanıcı', expected_tender_sha256: getTenderReview(result)?.review_sha256, expected_contract_sha256: getContractReview(result)?.review_sha256, expected_payment_sha256: getPaymentReview(result)?.review_sha256, expected_budget_sha256: getBudgetReview(result)?.review_sha256, expected_model_rationales_sha256: result.model_rationales?.bundle_sha256, expected_rag_rationales_sha256: result.rag_rationales?.bundle_sha256, expected_process_sha256: result.process_review?.review_sha256, expected_process_rag_sha256: result.process_rag_rationales?.bundle_sha256 }))
      // A draft can finish while the earlier snapshot's save response is in flight.
      if (displayedSession.current !== result.review_session_id) return
      if (!isCaseDetail(value.case)) throw new Error('Kaydedilen dosya doğrulanamadı.')
      onSaved(value.case.id)
    } catch (e) { if (displayedSession.current === result.review_session_id) setError(e instanceof Error ? e.message : 'İnceleme kaydedilemedi.') }
    finally { setBusy(false) }
  }
  return <section className="rounded-xl border border-teal-200 bg-teal-50/30 p-5 dark:border-teal-900 dark:bg-teal-950/20" aria-label="İncelemeyi kaydet">
    {savedId ? <div className="flex flex-wrap items-center justify-between gap-3"><p role="status" className="text-sm font-medium">İnceleme bu bilgisayara kaydedildi.</p><div className="flex flex-wrap gap-2"><Button asChild size="sm" variant="outline"><Link to={`/dosyalar/${savedId}`}>Dosyayı aç</Link></Button><Button asChild size="sm" variant="outline"><a href={`/api/operator/cases/${savedId}/report`} target="_blank" rel="noreferrer"><Printer />Yazdır / PDF kaydet</a></Button></div></div>
      : <><div className="flex flex-wrap items-end gap-3"><div className="min-w-0 flex-1 space-y-2"><label htmlFor="local-case-title" className="text-sm font-medium">İnceleme adı</label><input id="local-case-title" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={name} maxLength={180} onChange={e => setName(e.target.value)} /></div><Button onClick={save} disabled={busy || !name.trim()}><Save />{busy ? 'Kaydediliyor…' : 'İncelemeyi kaydet'}</Button></div><p className="mt-2 text-xs leading-relaxed text-muted-foreground">Kayıtlar ve bulgular yalnız kaydettiğinizde bu bilgisayarda saklanır. Daha sonra durum ve not ekleyebilirsiniz.</p></>}
    {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
  </section>
}
