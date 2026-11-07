import { useEffect, useId, useRef, useState } from 'react'
import { Download, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { jsonRequest, localRequest, type ExecutionPreference } from '@/lib/local-workspace'
import { isReviewResult, type ReviewResult } from '@/lib/procurement-legal'
import { isRagBundle, isRagUpdate, latestRag, verifyRagDigests, type RagBundle } from '@/lib/rag-rationales'
import {findingChoiceLabel,findingRecordIds} from '@/lib/finding-context'

const reasons: Record<string, string> = { no_verified_retrieval: 'Bu tarih ve kapsamda ilgili bir hüküm getirilemedi.', unsupported_operation: 'Bu işlem türü için RAG bağlantısı henüz desteklenmiyor.',
  missing_transaction_dates: 'Bulgunun kaynak kayıtlarından işlem tarihi belirlenemedi.', mixed_source_versions: 'Bulgu birden fazla hüküm dönemini kapsıyor; tek sürümle açıklama hazırlanmadı.', packet_limit: 'Bulgunun kanıtları modelin bu istek için ayrılan sınırını aşıyor.',
  provider_unavailable: 'Yerel modele erişilemedi.', provider_error: 'Yerel model isteği tamamlanamadı.', incomplete_generation: 'Model yanıtı tamamlanmadı.', model_mismatch: 'Yanıt beklenen yerel modelle eşleşmedi.' }

export function RagRationalePanel({ result, onUpdated, executionPreference }: { result: ReviewResult; onUpdated?: (next: ReviewResult) => void; executionPreference?: ExecutionPreference }) {
  const bundle = isRagBundle(result.rag_rationales, result) ? result.rag_rationales : undefined
  const [selected, setSelected] = useState(bundle?.attempts.at(-1)?.finding_id ?? result.findings[0]?.id ?? '')
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [localMemorySaver, setLocalMemorySaver] = useState(false)
  const memorySaver = executionPreference?.memorySaver ?? localMemorySaver
  const setMemorySaver = executionPreference?.onChange ?? setLocalMemorySaver
  const [verifiedBundle, setVerifiedBundle] = useState<RagBundle>()
  const verified = !!bundle && verifiedBundle === bundle
  const pending = useRef<AbortController | null>(null), id = useId()
  const documentUrl = (documentId: string, checksum: string) => result.source_verification.documents.find(d => d.id === documentId && d.verified && d.sha256 === checksum)?.url
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => {
    let alive = true
    if (bundle) void verifyRagDigests(bundle, result).then(() => { if (alive) setVerifiedBundle(bundle) }).catch(() => { if (alive) { setVerifiedBundle(undefined); setError('Kayıtlı RAG açıklamasının bütünlüğü doğrulanamadı.') } })
    return () => { alive = false }
  }, [bundle, result])
  async function generate() {
    if (!onUpdated || !result.review_session_id || busy) return
    const controller = new AbortController(); pending.current = controller
    setBusy(true); setError('')
    try {
      const next = await localRequest<unknown>('/api/operator/rag-rationales', { ...jsonRequest('POST', {
        session_id: result.review_session_id, expected_analysis_sha256: result.analysis_sha256,
        expected_rag_rationales_sha256: bundle?.bundle_sha256, finding_id: selected, profile: memorySaver ? 'memory_saver' : 'standard',
      }), signal: controller.signal })
      if (controller.signal.aborted) return
      if (!isReviewResult(next) || !isRagUpdate(next, result, selected)) throw Error('RAG yanıtı bu incelemeye ait değil. Önceki bulgular korunuyor.')
      await verifyRagDigests(next.rag_rationales!, next)
      if (!controller.signal.aborted) onUpdated(next)
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'RAG açıklaması hazırlanamadı.') }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  function download() {
    if (!bundle || !verified) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a'); a.href = url; a.download = 'rag-kaynakli-aciklama.json'; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  if (!result.findings.length && !bundle) return null
  return <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-6" data-testid="rag-rationale-panel" aria-label="RAG ile kaynaklı LLM açıklaması">
    <h2 className="flex items-center gap-2 font-semibold"><Sparkles className="size-4" aria-hidden />RAG ile kaynaklı LLM açıklaması</h2>
    <p className="text-sm leading-7 text-muted-foreground">Bulgunun kayıtları ve hesaplamalarından hareketle ilgili hüküm metinleri aranır. Kurum, işlem türü ve bütün işlem tarihleri için kaynak getirilebilirse yerel model bu kanıtlardan açıklama yazar. Metin, hukuki karar veya bağımsız doğrulanmış gerekçe değildir.</p>
    {onUpdated && result.review_session_id && <div className="space-y-3"><label htmlFor={id} className="block text-sm">RAG ile açıklanacak bulgu</label><select id={id} className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" disabled={busy} value={selected} onChange={e => setSelected(e.target.value)}>{result.findings.map(f => <option key={f.id} value={f.id}>{findingChoiceLabel(result,f.id)}</option>)}</select><label className="flex gap-2 text-sm"><input type="checkbox" disabled={busy} checked={memorySaver} onChange={e => setMemorySaver(e.target.checked)} />RAG açıklamasını düşük bellekle çalıştır</label><Button variant="outline" disabled={busy || (bundle?.attempts.length ?? 0) >= 32} onClick={generate}><Sparkles aria-hidden />{busy ? 'Kaynaklar getiriliyor, model açıklıyor…' : 'RAG ile bulguyu açıkla'}</Button></div>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    {bundle && verified && <div className="space-y-4" data-testid="rag-rationale-output">{latestRag(bundle).map(row => <article key={row.finding_id} className="space-y-3 rounded-lg border p-4"><h3 className="text-sm font-semibold">{result.findings.find(f => f.id === row.finding_id)?.title}</h3><p className="break-words text-xs text-muted-foreground">Kayıtlar: {findingRecordIds(result,row.finding_id).join(', ')}</p>{row.status === 'llm_draft' && row.output ? <>{row.packet.sources?.map(s => <p key={s.source_id} className="rounded-lg bg-muted/40 p-3 text-xs leading-6"><strong>{s.law} · uygulama sınırı:</strong> {s.mapping_limit}</p>)}<p className="text-sm leading-7">{row.output.case_summary}</p>{row.output.connections.map((c, index) => <div key={index}><p className="text-sm leading-7">{c.explanation}</p><p className="text-xs text-muted-foreground">Olgular: {c.fact_ids.join(', ')} · Kaynaklar: {c.source_ids.join(', ')}</p></div>)}<p className="text-sm font-medium">Doğrulama konuları · modelin seçtikleri önce</p><ul className="list-disc space-y-1 pl-5 text-sm leading-7">{row.packet.questions?.toSorted((a, b) => Number(!row.output!.question_ids.includes(a.id)) - Number(!row.output!.question_ids.includes(b.id))).map(q => <li key={q.id}>{q.text}</li>)}</ul></> : <p className="text-sm leading-7">{reasons[row.failure_code ?? ''] ?? 'Model yanıtı kaynak ve metin denetiminden geçmedi; açıklama taslağı kabul edilmedi.'}</p>}
      <details><summary className="cursor-pointer text-sm font-medium">Bulgu, getirilen hükümler ve işlem tarihleri</summary><div className="mt-3 space-y-4">{row.packet.facts?.map(f => <p key={f.id} className="text-sm">{f.id} · {f.label}: {f.value}</p>)}{row.packet.sources?.map(s => <div key={s.source_id}><p className="text-sm font-medium">{s.law} · {s.article}</p><p className="text-xs text-muted-foreground">İşlem tarihleri: {s.transaction_dates.join(', ')}</p>{s.excerpts.map(e => <div key={e.id}><blockquote className="mt-2 break-words border-l-2 border-teal-700 pl-3 text-sm leading-7">{e.text}</blockquote>{documentUrl(e.document_id, e.document_sha256) && <a href={documentUrl(e.document_id, e.document_sha256)} target="_blank" rel="noreferrer" className="mt-1 inline-block text-xs underline">Resmî metni aç</a>}</div>)}</div>)}</div></details>
      {bundle.attempts.filter(a => a.finding_id === row.finding_id).at(-1)?.status !== 'llm_draft' && row.status === 'llm_draft' && <p className="text-xs text-muted-foreground">Son deneme başarısız; önceki kabul edilmiş taslak gösteriliyor.</p>}</article>)}<Button size="sm" variant="outline" onClick={download}><Download aria-hidden />RAG üretim ve kaynak kaydını indir</Button><p className="text-xs leading-6 text-muted-foreground">İstek, ham yanıt, kayıt bağlantıları ve getirilen metinler saklanır. Bu açıklamayı dosyanıza eklemek için incelemeyi kaydedin.</p></div>}
  </section>
}
