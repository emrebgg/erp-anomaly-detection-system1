import { ArrowRight, LoaderCircle, Play, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ReviewStatusBadge } from '@/components/procurement-finding'
import { Button } from '@/components/ui/button'
import { reviewProcurement, type ReviewResult } from '@/lib/procurement-legal'
import { type Demonstration } from '@/lib/procurement-project'

function Outcome({ result, demo, index }: { result: ReviewResult; demo: Demonstration; index: number }) {
  const control = result.controls.find(c => c.id === demo.control)!
  const findings = result.findings.filter(f => f.control === demo.control)
  const facts = result.facts.filter(f => findings.some(g => g.fact_ids.includes(f.id)))
  const threshold = demo.control === 'direct_22d_limit' ? result.threshold_checks[0] : undefined
  const source = result.sources.find(s => s.id === demo.source_id)!
  return <article className="min-w-0 space-y-4 rounded-lg border bg-card p-5" data-testid={`demo-outcome-${index}`}>
    <div className="flex flex-wrap items-center justify-between gap-3"><h4 className="text-sm font-semibold">{demo.variants[index].label}</h4>{threshold?.status === 'not_applicable' ? <span className="rounded-md border px-2 py-1 text-xs">Kapsam dışında</span> : <ReviewStatusBadge status={control.status} />}</div>
    <p className="text-sm leading-relaxed">{findings[0]?.observation ?? (control.status === 'no_signal' ? 'Bu kontrol altında inceleme işareti üretilmedi. Bu sonuç hukuki uygunluk onayı değildir.' : 'Kapsam veya belge koşulu sağlanmadığı için bu kontrol uygulanamadı.')}</p>
    <dl className="space-y-2 text-xs">{facts.map(f => <div key={f.id} className="flex flex-wrap justify-between gap-2 border-b pb-2"><dt className="text-muted-foreground">{f.label}</dt><dd className="font-medium tabular-nums">{f.value}</dd></div>)}{threshold?.limit && <><div><dt className="text-muted-foreground">İşlem gününde seçilen standart sınır</dt><dd className="mt-1 font-medium tabular-nums">{threshold.limit.amount} {threshold.limit.currency} · {threshold.limit.effective_from} / {threshold.limit.effective_to}</dd></div></>}</dl>
    {!!control.limitations.length && <p className="text-xs leading-relaxed text-muted-foreground">{control.limitations.join(' ')}</p>}
    <div className="border-t pt-3 text-xs leading-relaxed"><p className="font-medium">{source.law} · {source.article}</p><p className="mt-1 text-muted-foreground">{source.temporal_validation ? 'Seçili hüküm için tarihsel kaynak kaydı var.' : 'Tarihsel hüküm doğrulanmadı; LLM’ye hukuki dayanak olarak verilmez.'}</p></div>
    <Button asChild size="sm" variant="outline" className="print:hidden"><Link to={`/satin-alma-inceleme?demo=${demo.id}&variant=${index}`}>Kayıtları ve dayanağı aç<ArrowRight /></Link></Button>
  </article>
}

export function ProcurementDemonstration({ demo }: { demo: Demonstration }) {
  const [results, setResults] = useState<[ReviewResult, ReviewResult]>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const request = useRef<AbortController | null>(null)
  const generation = useRef(0)
  useEffect(() => () => { generation.current++; request.current?.abort() }, [])
  async function run() {
    request.current?.abort(); const controller = new AbortController(); request.current = controller
    const current = ++generation.current; setResults(undefined); setError(''); setBusy(true)
    try {
      const pair = await Promise.all(demo.variants.map(v => reviewProcurement(v.input, controller.signal)))
      if (controller.signal.aborted || current !== generation.current) return
      if (pair.some(r => !r.controls.some(c => c.id === demo.control) || !r.sources.some(s => s.id === demo.source_id))
        || pair[0].engine_sha256 !== pair[1].engine_sha256 || pair[0].source_verification.registry_sha256 !== pair[1].source_verification.registry_sha256
        || pair.some(r => r.explanation.mode !== 'template_only' || r.explanation.attempts !== 0)) throw new Error('İki sonuç aynı kontrol ve kaynak sürümüyle hazırlanamadı. Yeniden deneyin.')
      setResults(pair as [ReviewResult, ReviewResult])
    } catch (e) { if (current === generation.current && !controller.signal.aborted) { setError(e instanceof Error ? e.message : 'Karşılaştırma hazırlanamadı.'); controller.abort() } }
    finally { if (current === generation.current) setBusy(false) }
  }
  return <div className="space-y-4" data-testid="project-demo">
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h3 className="font-semibold">{demo.title}</h3><p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">{demo.question}</p></div><Button onClick={run} disabled={busy} variant="outline" className="print:hidden">{busy ? <LoaderCircle className="animate-spin" /> : results ? <RotateCcw /> : <Play />}{busy ? 'Karşılaştırılıyor…' : results ? 'Yeniden çalıştır' : 'Karşılaştırmayı çalıştır'}</Button></div>
    {!results && !busy && !error && <div className="grid gap-3 sm:grid-cols-2">{demo.variants.map(v => <p key={v.label} className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">{v.label}</p>)}</div>}
    <div role="status" aria-live="polite" className={busy ? 'text-sm text-muted-foreground' : 'sr-only'}>{busy ? 'Aynı kayıtların iki sürümü gerçek inceleme motoruyla değerlendiriliyor.' : results ? 'İki inceleme sonucu hazır.' : ''}</div>
    {error && <p role="alert" className="rounded-lg border border-destructive/30 p-4 text-sm text-destructive">{error}</p>}
    {results && <><div className="grid gap-4 lg:grid-cols-2 print:grid-cols-2">{results.map((r, i) => <Outcome key={r.analysis_sha256} result={r} demo={demo} index={i} />)}</div><details className="text-xs text-muted-foreground print:hidden"><summary className="cursor-pointer">Tekrarlanabilirlik kaydı</summary><dl className="mt-3 space-y-2 break-all"><div><dt>Ortak kontrol kodu özeti</dt><dd>{results[0].engine_sha256}</dd></div><div><dt>Ortak mevzuat paketi özeti</dt><dd>{results[0].source_verification.registry_sha256}</dd></div>{results.map((r, i) => <div key={r.analysis_sha256}><dt>{demo.variants[i].label} · analiz özeti</dt><dd>{r.analysis_sha256}</dd></div>)}</dl></details></>}
    <p className="text-xs leading-relaxed text-muted-foreground">İki sürümde yalnız {({ completeness: 'kabul aktarımının tamlığı', 'transaction-date': 'alım tarihi', scope: 'kamu ihale kapsamı beyanı', 'medical-basis': 'tıbbi ürün grubu' } as Record<string, string>)[demo.id]} değişir. Kurum ve veri tamlığı bilgileri varsayımsal beyanlardır. Bu gösterimde LLM çağrılmaz; hukuki gerekçenin doğruluğu ölçülmez.</p>
  </div>
}
