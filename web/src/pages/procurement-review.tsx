import { ProcessReviewPanel, ProcessFindingDetail } from '@/components/process-review-panel'
import { ProcessRagPanel } from '@/components/process-rag-panel'
import { LocalModelStatus } from '@/components/local-model-status'
import { ReviewProgress } from '@/components/review-progress'
import { commonFindings, getProcessReview, getProcessDraft, clearProcessDrafts, type ProcessOptions } from '@/lib/process-review'
import { isProcessOptions } from '@/lib/process-options'
import { ModelRationalePanel } from '@/components/model-rationale-panel'
import { RagRationalePanel } from '@/components/rag-rationale-panel'
import { ArrowLeft, ArrowRight, CheckCircle2, Download, FileUp, FolderOpen, LoaderCircle, Pencil, RotateCcw } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ChangeEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ProcurementContext } from '@/components/procurement-context'
import { INSTITUTIONS } from '@/lib/procurement-display'
import { ProcurementFinding, ReviewStatusBadge } from '@/components/procurement-finding'
import { ProcurementRecordPanel } from '@/components/procurement-records'
import { ProcurementExpertExport } from '@/components/procurement-expert-export'
import { ProcurementGroundedExplanation } from '@/components/procurement-grounded-explanation'
import { LocalCaseActions } from '@/components/local-case-actions'
import { clearLocalDraft, getLocalDraft, keepLocalDraft, uuid } from '@/lib/local-workspace'
import { ProcurementSourceSummary, ProcurementThresholds } from '@/components/procurement-legal-sources'
import { useApi } from '@/hooks/use-api'
import { isCaseInput, PROCUREMENT_VERSION, reviewProcurement, type CaseInput, type Examples, type ReviewResult } from '@/lib/procurement-legal'
import { cn } from '@/lib/utils'
import { previewProcurementFile, ImportFailure, type ImportPreview, type ImportIssue } from '@/lib/procurement-import'
import { isDemonstrations, type Demonstrations } from '@/lib/procurement-project'

const TABLES = { invoices: 'fatura', payments: 'ödeme', orders: 'sipariş', receipts: 'kabul' }
function download(value: unknown, name: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a'); a.href = url; a.download = name; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function Workspace({ examples, initialId, operatorMode = false, initialProcessOptions }: { examples: Examples; initialId?: string; operatorMode?: boolean; initialProcessOptions?:ProcessOptions }) {
  const navigate=useNavigate()
  const initial = examples.items.find(e => e.id === initialId) ?? examples.items.find(e => e.id === 'model-transfer') ?? examples.items.find(e => e.id === 'line_signals') ?? examples.items[0]
  const cached = operatorMode ? getLocalDraft() : undefined
  const draft = cached && (initialId === 'local-empty' || cached.key === initialId) ? cached : undefined
  const [selected, setSelected] = useState(draft?.selected ?? initial.id)
  const [processSeed,setProcessSeed]=useState<ProcessOptions|undefined>(draft?.processInput??initialProcessOptions)
  const [input, setInput] = useState<CaseInput>(draft?.input ?? initial.payload)
  const [fileName, setFileName] = useState(draft?.fileName ?? '')
  const [result, setResult] = useState<ReviewResult | undefined>(draft?.result)
  const [savedId, setSavedId] = useState<string | undefined>(draft?.savedId)
  const [ragMemorySaver, setRagMemorySaver] = useState(false)
  const [processMemorySaver, setProcessMemorySaver] = useState<{ review: string; enabled: boolean }>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [importing, setImporting] = useState(false)
  const [importPreview, setImportPreview] = useState<ImportPreview>()
  const [importIssues, setImportIssues] = useState<ImportIssue[]>([])
  const [findingId, setFindingId] = useState('')
  const [filter, setFilter] = useState('all')
  const [detailsOpen, setDetailsOpen] = useState(false)
  const request = useRef<AbortController | null>(null)
  const generation = useRef(0)
  const fileInput = useRef<HTMLInputElement | null>(null)
  const resultsHeading = useRef<HTMLHeadingElement | null>(null)
  const errorNotice = useRef<HTMLDivElement | null>(null)
  const hasRecords = [input.orders, input.invoices, input.payments, input.receipts, input.order_lines ?? [], input.invoice_lines ?? [], input.receipt_lines ?? []].some(rows => rows.length > 0)
  useEffect(() => { if (operatorMode) keepLocalDraft({ key: initialId || 'local-empty', input, result, selected, fileName, savedId, ...(processSeed?{processInput:processSeed}:{}) }) }, [operatorMode, initialId, input, result, selected, fileName, savedId, processSeed])
  useEffect(() => {
    if (!operatorMode || savedId || !hasRecords) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [operatorMode, savedId, hasRecords])
  useEffect(() => () => { generation.current++; request.current?.abort() }, [])
  useEffect(() => { if (result) resultsHeading.current?.focus() }, [result])
  useEffect(() => { if (error) errorNotice.current?.focus() }, [error])
  function replace(next: CaseInput,keepHistory=true) {
    setRagMemorySaver(false); setProcessMemorySaver(undefined)
    if(!keepHistory)setProcessSeed(undefined)
    else if(result){const review=getProcessReview(result);const options=getProcessDraft(result.analysis_sha256,review?.review_sha256)?.options??review?.input;if(options)setProcessSeed(options)}
    setSavedId(undefined)
    generation.current++; request.current?.abort(); setBusy(false); setImporting(false); setImportPreview(undefined); setImportIssues([]); setResult(undefined); setError(''); setFilter('all'); setDetailsOpen(false); setInput(next)
  }
  function mayDiscard() {
    return !operatorMode || !!savedId || !hasRecords || window.confirm('Kaydedilmemiş inceleme yerine yeni kayıtlar açılsın mı?')
  }
  function newReview(){
    if(operatorMode&&!clearLocalDraft())return
    const next=(operatorMode?examples.items.find(e=>e.id==='local-empty'):undefined)??initial
    setFileName('');setSelected(next.id);replace(next.payload,false)
    if(operatorMode)navigate('/satin-alma-inceleme')
  }
  async function run() {
    setRagMemorySaver(false); setProcessMemorySaver(undefined)
    clearProcessDrafts()
    setSavedId(undefined)
    request.current?.abort(); const controller = new AbortController(); request.current = controller
    const current = ++generation.current; setBusy(true); setError(''); setResult(undefined)
    try {
      const response = await reviewProcurement(input, controller.signal)
      if (generation.current === current) { setResult(response); setFindingId(response.findings[0]?.id ?? ''); setFilter('all') }
    } catch (e) { if (generation.current === current && !controller.signal.aborted) setError(e instanceof Error ? e.message : 'İnceleme hazırlanamadı.') }
    finally { if (generation.current === current) setBusy(false) }
  }
  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]; event.target.value = ''; if (!file) return
    if (!mayDiscard()) return
    setRagMemorySaver(false); setProcessMemorySaver(undefined)
    setSavedId(undefined)
    const current = ++generation.current; request.current?.abort(); const controller = new AbortController(); request.current = controller
    setBusy(false); setImporting(true); setImportPreview(undefined); setImportIssues([]); setResult(undefined); setError('')
    try {
      const preview = await previewProcurementFile(file, controller.signal)
      if (generation.current === current) { setProcessSeed(undefined); setInput(preview.input); setImportPreview(preview); setSelected('uploaded'); setFileName(file.name); setFilter('all'); setDetailsOpen(false) }
    } catch (e) { if (generation.current === current && !controller.signal.aborted) { setError(e instanceof Error ? e.message : 'Dosya okunamadı.'); if (e instanceof ImportFailure) setImportIssues(e.issues) } }
    finally { if (generation.current === current) setImporting(false) }
  }
  const title = selected === 'uploaded' ? fileName || 'Yüklenen kayıtlar' : examples.items.find(e => e.id === selected)?.title ?? 'Satın alma dosyası'
  const counts = Object.entries(TABLES).map(([key, label]) => `${input[key as keyof typeof TABLES].length} ${label}`).join(' · ')
  const findings = result ? commonFindings(result).filter(f => filter === 'all' || f.status === filter) : []
  const active = findings.find(f => f.id === findingId) ?? findings.find(f=>f.status==='review_candidate') ?? findings[0]
  const findingRecords = useMemo(() => {
    if (!result) return new Map<string, string[]>()
    const facts = new Map(result.facts.map(f => [f.id, f]))
    const evidence = new Map(result.evidence.map(e => [e.id, e.record]))
    return new Map(result.findings.map(f => [f.id, [...new Set(f.fact_ids.flatMap(id =>
      facts.get(id)?.evidence_ids.map(key => evidence.get(key)?.id).filter((id): id is string => typeof id === 'string') ?? []))]]))
  }, [result])
  const candidates = result ? commonFindings(result).filter(f => f.status === 'review_candidate').length : 0
  const missing = result ? commonFindings(result).filter(f => f.status === 'insufficient_evidence').length : 0
  return <div className="space-y-5">
    {operatorMode&&<LocalModelStatus />}
    <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground" aria-label="İnceleme aşaması"><span className={cn('rounded-full px-3 py-1.5', !result && 'bg-teal-50 text-teal-900 dark:bg-teal-950 dark:text-teal-100')}>1 · Kayıtları hazırla</span><ArrowRight className="size-3.5" aria-hidden /><span className={cn('rounded-full px-3 py-1.5', result && 'bg-teal-50 text-teal-900 dark:bg-teal-950 dark:text-teal-100')}>2 · Bulguları incele</span></div>
    {importIssues.length > 0 && <div className="overflow-x-auto rounded-lg border p-4"><p className="mb-3 text-sm font-medium">Düzeltilmesi gereken alanlar</p><table className="w-full text-left text-xs"><thead><tr><th className="pr-3 pb-2">Sayfa</th><th className="pr-3 pb-2">Satır</th><th className="pr-3 pb-2">Alan</th><th className="pb-2">Açıklama</th></tr></thead><tbody>{importIssues.map((v, i) => <tr key={i} className="border-t align-top"><td className="pr-3 py-2">{v.sheet ?? 'Dosya'}</td><td className="pr-3 py-2">{v.row ?? '—'}</td><td className="pr-3 py-2">{v.field ?? '—'}</td><td className="py-2">{v.message}</td></tr>)}</tbody></table></div>}
    {error && <div ref={errorNotice} tabIndex={-1} role="alert" className="rounded-lg border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">{error}</div>}
    {!result ? <section className="overflow-hidden rounded-xl border bg-card" aria-labelledby="prepare-heading">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5 sm:px-7"><div><h2 id="prepare-heading" className="text-lg font-semibold tracking-tight">İncelenecek kayıtlar</h2><p className="mt-1 text-sm text-muted-foreground">Bir örnek seçin veya satın alma dosyanızı yükleyin.</p></div><Badge variant="outline">{input.context.data_origin !== 'user_supplied' ? 'Örnek veri · sentetik' : 'Yüklenen kayıtlar'}</Badge></div>
      <div className="space-y-5 p-5 sm:p-7"><div className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]"><div className="min-w-0 space-y-2"><label htmlFor="procurement-example" className="text-sm font-medium">Çalışma örneği</label><select id="procurement-example" className="w-full min-w-0 rounded-lg border bg-background px-3 py-2.5 text-sm" value={selected} onChange={e => { const item = examples.items.find(i => i.id === e.target.value); if (item && mayDiscard()) { setSelected(item.id); setFileName(''); replace(item.payload,false) } }}>{examples.items.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}{selected === 'uploaded' && <option value="uploaded">{fileName || 'Yüklenen kayıtlar'}</option>}</select></div><Button variant="outline" onClick={() => fileInput.current?.click()}><FileUp />Dosya yükle</Button><input ref={fileInput} className="sr-only" type="file" accept=".json,.xlsx,application/json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" aria-label="ERP aktarım dosyası" onChange={upload} /></div>
        <div className="flex items-start gap-3 rounded-lg bg-muted/40 px-4 py-3"><FolderOpen className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden /><div className="min-w-0 text-sm"><p className="font-medium">{title}</p><p className="mt-1 text-xs text-muted-foreground">{counts}{input.invoice_lines?.length ? ` · ${input.invoice_lines.length} fatura kalemi` : ''}</p></div></div>
        {input.model_case && <div className="rounded-lg border border-teal-200 bg-teal-50/40 p-4 dark:border-teal-900 dark:bg-teal-950/20"><p className="text-sm font-medium">Modelden aktarılan kayıt</p><p className="mt-1 break-all text-xs text-muted-foreground">{input.model_case.cohort} · {input.model_case.identity}</p><p className="mt-2 text-xs leading-relaxed">Özgün karar korunur. Ülke, kurum ve eksik belgeler tahmin edilmez; getirilen geçmiş tam sayılmaz.</p></div>}
        {importPreview && <div className="rounded-lg border border-teal-200 bg-teal-50/40 p-4 dark:border-teal-900 dark:bg-teal-950/20" data-testid="import-preview"><p className="text-sm font-medium">Dosya önizlemesi hazır</p><p className="mt-1 text-xs text-muted-foreground">Yukarıdaki kayıt sayılarını ve kapsamı kontrol edip incelemeyi başlatın. Dosya kalıcı olarak kaydedilmedi.</p>{importPreview.warning_count > 0 && <details className="mt-3 text-sm"><summary className="cursor-pointer">{importPreview.warning_count} bağlantı veya kapsam uyarısı</summary><ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-muted-foreground">{importPreview.warnings.map((w, i) => <li key={i}>{w.sheet}{w.row ? ` · kayıt ${w.row}` : ''}: {w.message}</li>)}</ul></details>}</div>}
        {operatorMode && !hasRecords && <div className="rounded-lg border border-dashed border-teal-300 bg-teal-50/40 p-4 text-sm leading-7 dark:border-teal-800 dark:bg-teal-950/20"><p className="font-medium">İncelemeye bir dosya ekleyerek başlayın.</p><p className="text-muted-foreground">“Dosya yükle” ile Excel veya JSON dosyanızı seçin. Elinizde dosya yoksa yukarıdan bir çalışma örneği seçebilirsiniz.</p><a download href="/api/procurement-legal/templates/blank" className="mt-2 inline-flex items-center gap-2 font-medium text-primary underline underline-offset-4"><Download className="size-4" />Boş Excel şablonunu indir</a></div>}
        <ProcurementContext input={input} onChange={replace} />
        <div className="flex flex-wrap items-center justify-between gap-4 border-t pt-5"><label className="flex max-w-lg items-start gap-2 text-sm"><input className="mt-1" type="checkbox" disabled={importing} checked={input.provider === 'ollama'} onChange={e => replace({ ...input, provider: e.target.checked ? 'ollama' : 'template' })} /><span>{operatorMode ? 'Yerel model mevzuat dayanağını ve belge önceliğini seçsin' : 'Yerel yapay zekâ ile açıklama taslağı ekle'}<span className="mt-1 block text-xs text-muted-foreground">{operatorMode ? 'İsteğe bağlıdır. Kullanılamazsa açıklama model olmadan hazırlanır.' : 'Uzman incelemesi gerekir. Model kullanılamazsa kaynak özeti gösterilir.'}</span></span></label><Button onClick={run} disabled={busy || importing || (operatorMode && !hasRecords)} className="w-full bg-teal-800 text-white hover:bg-teal-900 sm:w-auto dark:bg-teal-400 dark:text-teal-950 dark:hover:bg-teal-300">{busy ? <LoaderCircle className="animate-spin" /> : <ArrowRight />}{busy ? 'İnceleniyor…' : 'İncelemeyi başlat'}</Button></div>
        <div className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground"><Link to={operatorMode ? '/yardim' : '/veri-kaynaklari'} className="underline underline-offset-4">Veri aktarımı ve şablonlar</Link><button type="button" className="underline underline-offset-4" onClick={() => download(input, 'satin-alma-aktarim.json')}>Bu kayıtları indir</button><span>Hasta bilgisi gerekmez.</span></div>
      </div></section> : <div className="space-y-5" data-testid="procurement-results">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 ref={resultsHeading} tabIndex={-1} className="text-lg font-semibold tracking-tight outline-none">İnceleme sonuçları</h2><p className="mt-1 text-xs text-muted-foreground">{title} · {INSTITUTIONS[input.context.institution_type]}</p></div><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => replace(input)}><Pencil />Verileri düzenle</Button>{!operatorMode && <Button size="sm" variant="outline" onClick={() => download(result, 'satin-alma-inceleme.json')}><Download />Raporu indir</Button>}</div></div>
      <div className="grid grid-cols-3 divide-x rounded-xl border bg-card" aria-label="İnceleme özeti">{[[candidates, 'İnceleme adayı', 'text-amber-800 dark:text-amber-300'], [missing, 'Kanıtı eksik bulgu', ''], [result.controls.filter(c => c.status === 'no_signal').length, 'İşaret bulunmayan kontrol', 'text-teal-800 dark:text-teal-300']].map(([count, label, color]) => <div key={label} className="p-4 sm:px-6"><p className={cn('text-2xl font-semibold tabular-nums', color)}>{count}</p><p className="mt-1 text-xs text-muted-foreground">{label}</p></div>)}</div>
      <p className="text-xs leading-relaxed text-muted-foreground">Ön inceleme · Hukuki sonuç belirlenmedi. Kaynak, kurum kapsamı ve asıl belgeler birlikte değerlendirilmelidir.{result.explanation.mode === 'template_fallback' ? ' Yapay zekâ yanıtı denetimleri geçmedi; kaynak özeti kullanıldı.' : ''}</p>
      {operatorMode&&<ReviewProgress result={result} saved={!!savedId} />}
      {operatorMode && result.review_session_id && <LocalCaseActions key={`save:${result.analysis_sha256}`} result={result} title={title} savedId={savedId} onSaved={setSavedId} />}
      {commonFindings(result).length ? <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]"><section aria-label="Bulgu listesi" className="overflow-hidden rounded-xl border bg-card"><div className="border-b p-4"><h3 className="text-sm font-semibold">Bulgular</h3><div className="mt-3 flex flex-wrap gap-1">{[['all', 'Tümü'], ['review_candidate', 'Adaylar'], ['insufficient_evidence', 'Eksik kanıt']].map(([id, name]) => <button key={id} type="button" aria-pressed={filter === id} onClick={() => setFilter(id)} className={cn('rounded-md px-2 py-1.5 text-xs hover:bg-muted', filter === id ? 'bg-muted font-semibold' : 'text-muted-foreground')}>{name}</button>)}</div></div><div className="max-h-[560px] overflow-y-auto p-2">{findings.map(f => <button key={f.id} type="button" data-testid="finding-list-item" aria-pressed={active?.id === f.id} onClick={() => setFindingId(f.id)} className={cn('mb-1 w-full rounded-lg border-l-2 border-l-transparent p-3 text-left hover:bg-muted/60', active?.id === f.id && 'border-l-teal-700 bg-teal-50/60 dark:border-l-teal-400 dark:bg-teal-950/25')}><span className="block text-sm font-medium leading-snug">{f.title}</span><span className="mt-1 block text-xs text-muted-foreground">{f.method}</span>{(findingRecords.get(f.id)?.length ?? 0) > 0 && <span className="mt-1 line-clamp-2 block break-all text-xs text-muted-foreground">Kayıt: {findingRecords.get(f.id)!.slice(0, 3).join(', ')}{findingRecords.get(f.id)!.length > 3 && ` · +${findingRecords.get(f.id)!.length - 3} kayıt`}</span>}<span className="mt-2 block"><ReviewStatusBadge status={f.status} /></span><span className="mt-2 line-clamp-2 block text-xs leading-relaxed text-muted-foreground">{f.observation}</span></button>)}{!findings.length && <p className="p-3 text-sm text-muted-foreground">Bu filtrede bulgu yok.</p>}</div></section><div className="min-w-0">{active ? active.recordFinding ? <ProcurementFinding key={active.id} finding={active.recordFinding} result={result} /> : <ProcessFindingDetail finding={active.processFinding!} review={getProcessReview(result)!} /> : <p className="rounded-xl border border-dashed p-8 text-sm text-muted-foreground">Başka bir filtre seçin.</p>}</div></div> : <div className="flex items-start gap-4 rounded-xl border border-teal-200 bg-teal-50/50 p-6 dark:border-teal-900 dark:bg-teal-950/20"><CheckCircle2 className="size-6 shrink-0 text-teal-700" aria-hidden /><div><h3 className="font-semibold">Temel kayıt kontrollerinde bulgu üretilmedi</h3><p className="mt-2 text-sm text-muted-foreground">Bu sonuç hukuki uygunluk onayı değildir. Değerlendirilemeyen kontrolleri aşağıdan görebilirsiniz.</p></div></div>}
      {operatorMode && <ProcessReviewPanel key={`process:${result.review_session_id ?? result.analysis_sha256}`} result={result} initialOptions={processSeed} onUpdated={next => { setResult(current => current?.review_session_id === result.review_session_id ? next : current); setSavedId(undefined) }} />}
      {operatorMode && <ProcessRagPanel key={`process-rag:${result.review_session_id ?? result.analysis_sha256}`} result={result} executionPreference={{ memorySaver: processMemorySaver?.review === result.process_review?.review_sha256 && processMemorySaver?.enabled === true, onChange: enabled => setProcessMemorySaver({ review: result.process_review?.review_sha256 ?? '', enabled }) }} onUpdated={next => { setResult(current => current?.review_session_id === result.review_session_id ? next : current); setSavedId(undefined) }} />}
      {operatorMode && <RagRationalePanel key={`rag:${result.review_session_id ?? result.analysis_sha256}`} result={result} executionPreference={{ memorySaver: ragMemorySaver, onChange: setRagMemorySaver }} onUpdated={next => { setResult(current => current?.review_session_id === result.review_session_id ? next : current); setSavedId(undefined) }} />}
      {operatorMode && <ModelRationalePanel key={`draft:${result.review_session_id ?? result.analysis_sha256}`} result={result} onUpdated={next => { setResult(current => current?.review_session_id === result.review_session_id ? next : current); setSavedId(undefined) }} />}
      {!operatorMode && !input.model_case && <ProcurementGroundedExplanation key={`grounded:${result.analysis_sha256}`} input={input} result={result} />}
      <ProcurementRecordPanel key={result.analysis_sha256} result={result} />
      {!operatorMode && <ProcurementExpertExport key={`expert:${result.analysis_sha256}`} result={result} />}
      <details className="rounded-xl border bg-card p-4" onToggle={e => setDetailsOpen(e.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Yapılan kontroller, kaynaklar ve sınırlar</summary>{detailsOpen && <div className="mt-5 space-y-4"><div className="divide-y rounded-lg border">{result.controls.map(c => <div key={c.id} className="flex flex-wrap justify-between gap-3 px-4 py-3 text-sm"><div><p className="font-medium">{c.title}</p><p className="mt-1 text-xs text-muted-foreground">{c.evaluated} değerlendirilen · {c.excluded} değerlendirilemeyen</p>{c.limitations.map(t => <p key={t} className="mt-1 max-w-3xl text-xs leading-relaxed text-muted-foreground">{t}</p>)}</div><ReviewStatusBadge status={c.status} /></div>)}</div>{result.model_review && <div className="rounded-lg border p-4 text-sm"><h3 className="font-semibold">Özgün model kararı</h3><p className="mt-2">{result.facts.find(f => f.label === 'Modelin önerdiği sınıf')?.value} · skor {result.model_review.system1.target_score.toLocaleString('tr-TR', { maximumFractionDigits: 4 })} · eşik {result.model_review.system1.threshold.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</p><p className="mt-2 text-xs text-muted-foreground">Sınıf değiştirilmedi. {result.model_review.record_count} özgün kayıt; geçmişin tamlığı doğrulanmadı.</p></div>}<ProcurementThresholds result={result} /><ProcurementSourceSummary result={result} />{result.submitted_exception && <p className="text-sm text-muted-foreground">Doğrulanmamış açıklama: {result.submitted_exception}</p>}</div>}</details>
      <Button variant="ghost" size="sm" onClick={newReview}><RotateCcw />Yeni inceleme</Button>
    </div>}
    <div role="status" aria-live="polite" className={busy || importing ? 'rounded-lg border p-4 text-sm text-muted-foreground' : 'sr-only'}>{importing ? 'Dosyanın alanları ve kayıt bağlantıları kontrol ediliyor…' : busy ? 'Kayıt ilişkileri, işlem tarihi ve mevzuat kapsamı inceleniyor…' : result ? `${candidates} inceleme adayı, ${missing} kanıtı eksik bulgu hazır.` : ''}</div>
  </div>
}

export function ProcurementReviewPage({ operatorMode = false }: { operatorMode?: boolean }) {
  const [query] = useSearchParams()
  useEffect(() => { const before = document.title; document.title = 'Satın alma incelemesi · ERP RegTech'; return () => { document.title = before } }, [])
  const state = useApi<Examples>('/api/procurement-legal/examples')
  const mismatch = state.data && (state.data.version !== PROCUREMENT_VERSION || !Array.isArray(state.data.items) || !state.data.items.length || !state.data.items.every(item => isCaseInput(item.payload)))
  const checked = { ...state, data: mismatch || state.error ? undefined : state.data, error: mismatch ? new Error('Çalışma örnekleri doğrulanamadı.') : state.error }
  const cohort = query.get('cohort'), identity = query.get('identity'), example = query.get('example'), demo = query.get('demo'), variant = query.get('variant')
  const saved = query.get('saved')
  return <div className="mx-auto flex w-full max-w-6xl flex-col gap-6"><PageHeader title="Satın alma incelemesi" description="Kayıtları seçin. Bulguyu inceleyin. Dayanağını doğrulayın." /><Loadable state={checked} rows={5}>{examples => {
    const invalid = ((cohort !== null || identity !== null) && (!cohort || !identity || demo !== null || example !== null))
      || (demo !== null && (!demo || !['0', '1'].includes(variant ?? '') || example !== null))
      || (variant !== null && demo === null) || (example !== null && !examples.items.some(e => e.id === example))
    if (invalid) return <p role="alert" className="rounded-lg border p-5 text-sm">İnceleme bağlantısındaki örnek seçimi geçersiz. <Link to="/satin-alma-inceleme" className="underline">Yeni inceleme açın.</Link></p>
    if (operatorMode && saved) return uuid(saved) ? <LocalSavedWorkspace key={saved} identity={saved} examples={examples} /> : <p role="alert">Kayıtlı inceleme bağlantısı geçersiz.</p>
    if (operatorMode && (cohort || demo)) return <p role="alert">Bu bağlantı araştırma ekranına aittir. Menüden inceleme açın.</p>
    return cohort && identity ? <ModelTransferWorkspace key={`${cohort}:${identity}`} examples={examples} cohort={cohort} identity={identity} />
      : demo ? <DemonstrationWorkspace key={`${demo}:${variant}`} examples={examples} identity={demo} variant={Number(variant)} />
      : <Workspace key={example ?? 'default'} examples={examples} initialId={example ?? (operatorMode ? 'local-empty' : undefined)} operatorMode={operatorMode} />
  }}</Loadable></div>
}

function LocalSavedWorkspace({ examples, identity }: { examples: Examples; identity: string }) {
  const state = useApi<{ input: CaseInput; title: string;process_input?:ProcessOptions }>(`/api/operator/cases/${identity}/input`)
  const valid = state.data && isCaseInput(state.data.input) && typeof state.data.title === 'string' && (state.data.process_input===undefined||isProcessOptions(state.data.process_input))
  const checked = { ...state, data: valid ? state.data : undefined, error: state.error ?? (state.data && !valid ? new Error('Kaydedilmiş kayıtlar okunamadı.') : undefined) }
  return <Loadable state={checked} rows={4}>{data => <Workspace operatorMode initialProcessOptions={data.process_input} initialId={`reopen-${identity}`} examples={{ ...examples, items: [{ id: `reopen-${identity}`, title: data.title, payload: data.input }, ...examples.items] }} />}</Loadable>
}

function DemonstrationWorkspace({ examples, identity, variant }: { examples: Examples; identity: string; variant: number }) {
  const state = useApi<Demonstrations>('/api/procurement-legal/demonstrations')
  const valid = state.data && isDemonstrations(state.data)
  const demo = valid ? state.data?.items.find(d => d.id === identity) : undefined
  const checked = { ...state, data: demo && !state.error ? demo : undefined, error: state.error ?? (state.data && !demo ? new Error('Karşılaştırma örneği doğrulanamadı.') : undefined) }
  return <><Link to="/proje-ozeti" className="flex items-center gap-2 text-sm text-muted-foreground"><ArrowLeft className="size-4" />Proje özetine dön</Link><Loadable state={checked} rows={4}>{data => <Workspace initialId="controlled-demo" examples={{ ...examples, items: [{ id: 'controlled-demo', title: `${data.title} · ${data.variants[variant].label}`, payload: data.variants[variant].input }, ...examples.items] }} />}</Loadable></>
}

function ModelTransferWorkspace({ examples, cohort, identity }: { examples: Examples; cohort: string; identity: string }) {
  const state = useApi<{ version: string; input: CaseInput; packet_id: string }>(`/api/procurement-legal/model-transfer/${encodeURIComponent(cohort)}/${encodeURIComponent(identity)}`)
  const valid = state.data && state.data.version === PROCUREMENT_VERSION && isCaseInput(state.data.input) && state.data.input.model_case?.cohort === cohort && state.data.input.model_case?.identity === identity && state.data.input.context.data_origin === 'synthetic_model_evidence'
  const checked = { ...state, data: valid && !state.error ? state.data : undefined, error: state.error ?? (state.data && !valid ? new Error('Model aktarımı doğrulanamadı.') : undefined) }
  return <><Link to="/satin-alma-inceleme" className="flex items-center gap-2 text-sm text-muted-foreground"><ArrowLeft className="size-4" />Yeni incelemeye dön</Link><Loadable state={checked} rows={5}>{data => <Workspace key={data.packet_id} examples={{ ...examples, items: [{ id: 'model-transfer', title: 'Modelden aktarılan sentetik kayıt', payload: data.input }, ...examples.items] }} />}</Loadable></>
}
