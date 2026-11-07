import { cloneElement, useEffect, useId, useRef, useState, type FormEvent, type ReactElement } from 'react'
import { Download, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { jsonRequest, localRequest } from '@/lib/local-workspace'
import { RAG_OPERATIONS, verifyStandaloneRetrieval, type RagOperation, type RagRequest, type RagResult } from '@/lib/procurement-rag'
import type { Context, Source } from '@/lib/procurement-legal'

const selectClass = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
function Field({ text, children }: { text: string; children: ReactElement<{ id?: string }> }) {
  const id = useId()
  return <div className="min-w-0 space-y-2 text-sm"><label htmlFor={id} className="block">{text}</label>{cloneElement(children, { id })}</div>
}
function ScopeOptions() { return <><option value="unknown">Bilinmiyor</option><option value="included">Kapsamda olduğu bildiriliyor</option><option value="exempt">Kapsam dışında olduğu bildiriliyor</option></> }
const today = () => {
  const parts = new Intl.DateTimeFormat('en', { timeZone: 'Europe/Istanbul', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date())
  return ['year', 'month', 'day'].map(k => parts.find(p => p.type === k)!.value).join('-')
}

export function RagSourceSearch({ registry, sources }: { registry: string; sources: Source[] }) {
  const [query, setQuery] = useState(''), [transactionDate, setTransactionDate] = useState('')
  const [operation, setOperation] = useState<RagOperation>('unknown')
  const [context, setContext] = useState<Context>({ country: 'unknown', institution_type: 'unknown', procurement_scope: 'unknown', budget_scope: 'unknown',
    acceptance_scope: 'unknown', scope_reference: '', acceptance_scope_reference: '', audit_date: today(), data_origin: 'user_supplied' })
  const [result, setResult] = useState<RagResult>(), [error, setError] = useState(''), [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null), id = useId()
  useEffect(() => () => pending.current?.abort(), [])
  function clear() { pending.current?.abort(); setResult(undefined); setError(''); setBusy(false) }
  async function search(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const controller = new AbortController(); pending.current = controller
    setBusy(true); setError(''); setResult(undefined)
    const request: RagRequest = { query: query.trim(), context: { ...context, audit_date: today(), scope_reference: context.scope_reference.trim(), acceptance_scope_reference: context.acceptance_scope_reference?.trim() ?? '' },
      operation, transaction_date: transactionDate, limit: 3 }
    try {
      const raw = await localRequest<unknown>('/api/procurement-rag/retrieve', { ...jsonRequest('POST', request), signal: controller.signal })
      const next = await verifyStandaloneRetrieval(raw, request, registry, sources)
      if (!controller.signal.aborted) setResult(next)
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Mevzuat araması tamamlanamadı.') }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  function download() {
    if (!result) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
    const link = document.createElement('a'); link.href = url; link.download = 'mevzuat-kaynak-arama.json'; link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <details className="rounded-xl border bg-card p-5" data-testid="rag-source-search">
    <summary className="cursor-pointer font-semibold">İşleme uygun mevzuat ara</summary>
    <p className="mt-4 text-sm leading-7 text-muted-foreground">Konuya göre resmî hüküm metinlerini arayın. Türkçe ek farkları ve sınır/limit karşılığı da dikkate alınır. Kurum, işlem türü ve tarih sınırlarını karşılamayan kaynaklar getirilmez. Kapsam bilgisi sizin beyanınızdır; asıl belge doğrulaması değildir.</p>
    <form className="mt-4 space-y-4" onSubmit={search} onChange={clear} aria-busy={busy}>
      <Field text="İncelenecek konu"><Input required minLength={3} maxLength={2000} value={query} onChange={e => setQuery(e.target.value)} placeholder="Örnek: ilaç stoklanması ekonomik acil" /></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field text="İşlem türü"><select className={selectClass} value={operation} onChange={e => setOperation(e.target.value as RagOperation)}>{Object.entries(RAG_OPERATIONS).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></Field>
        <Field text="İşlem tarihi"><Input type="date" required max={today()} value={transactionDate} onChange={e => setTransactionDate(e.target.value)} /></Field>
        <Field text="İşlemin ülke kapsamı"><select className={selectClass} value={context.country} onChange={e => setContext({ ...context, country: e.target.value as Context['country'] })}><option value="unknown">Bilinmiyor</option><option value="TR">Türkiye</option><option value="foreign">Yabancı ülke</option></select></Field>
        <Field text="Kurum türü"><select className={selectClass} value={context.institution_type} onChange={e => setContext({ ...context, institution_type: e.target.value as Context['institution_type'] })}><option value="unknown">Bilinmiyor</option><option value="public_hospital">Kamu hastanesi</option><option value="public_entity">Kamu kurumu</option><option value="private_hospital">Özel hastane</option><option value="private_company">Özel işletme</option></select></Field>
        <Field text="Kamu ihale kapsamı"><select className={selectClass} value={context.procurement_scope} onChange={e => setContext({ ...context, procurement_scope: e.target.value as Context['procurement_scope'] })}><ScopeOptions /></select></Field>
        <Field text="Kamu bütçesi kapsamı"><select className={selectClass} value={context.budget_scope} onChange={e => setContext({ ...context, budget_scope: e.target.value as Context['budget_scope'] })}><ScopeOptions /></select></Field>
      </div>
      <Field text="Kurum ve işlem kapsamının belge referansı"><Input maxLength={500} value={context.scope_reference} onChange={e => setContext({ ...context, scope_reference: e.target.value })} /></Field>
      {operation === 'goods_tender' && <div className="grid gap-4 sm:grid-cols-2"><Field text="Mal muayene ve kabul kapsamı"><select className={selectClass} value={context.acceptance_scope} onChange={e => setContext({ ...context, acceptance_scope: e.target.value as Context['acceptance_scope'] })}><ScopeOptions /></select></Field><Field text="Mal alımı kapsamının belge referansı"><Input maxLength={500} value={context.acceptance_scope_reference} onChange={e => setContext({ ...context, acceptance_scope_reference: e.target.value })} /></Field></div>}
      <Button type="submit" variant="outline" disabled={busy || !query.trim()}><Search aria-hidden />{busy ? 'Kaynaklar aranıyor…' : 'İşleme uygun kaynakları getir'}</Button>
    </form>
    {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
    {result && <div role="status" className="mt-5 space-y-4" data-testid="rag-results">
      <p className="text-sm">{result.status === 'abstained' ? 'Bu sorgu ve kapsam bilgileriyle doğrulanmış bir hüküm getirilemedi. Bu sonuç, mevzuatta hüküm olmadığı anlamına gelmez.' : `${result.matches.length} kaynak getirildi. Kurum, işlem türü ve tarih kapıları beyan edilen bilgilere göre uygulandı.`}</p>
      {result.matches.map(match => <article key={match.source_id} className="space-y-3 rounded-lg border p-4"><h3 className="font-medium">{match.title}</h3><p className="text-sm">{match.law} · {match.article}</p>{match.excerpts.map(e => <blockquote key={e.id} className="break-words border-l-2 border-teal-700 pl-3 text-sm leading-7">{e.text}</blockquote>)}<p className="text-xs leading-6 text-muted-foreground">{match.mapping_limit}</p></article>)}
      <p className="text-xs leading-6 text-muted-foreground">{result.limitation} Bu adım yalnız kaynak getirir; LLM açıklaması üretmez.</p>
      <Button variant="outline" size="sm" onClick={download} aria-describedby={id}><Download aria-hidden />Arama ve kaynak kaydını indir</Button><p id={id} className="text-xs text-muted-foreground">Sorgu, kapsam, tarih, özgün metinler ve bütünlük bilgileri JSON dosyasında saklanır.</p>
    </div>}
  </details>
}
