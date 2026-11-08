import { ProcessReviewPanel, ProcessFindingDetail } from '@/components/process-review-panel'
import { ProcessRagPanel } from '@/components/process-rag-panel'
import { LocalModelStatus } from '@/components/local-model-status'
import { ReviewProgress } from '@/components/review-progress'
import { commonFindings, getProcessReview } from '@/lib/process-review'
import { ModelRationalePanel } from '@/components/model-rationale-panel'
import { RagRationalePanel } from '@/components/rag-rationale-panel'
import { LocalShell } from '@/components/layout/local-shell'
import { LocalHome } from '@/pages/local-home'
import { CaseRows } from '@/components/local-case-list'
import { LEGACY_STATE_NOTICE, mayHaveDefaultedStates } from '@/lib/local-state-origin'
import { PaymentReviewPage } from '@/pages/payment-review'
import { PaymentResults } from '@/components/payment-results'
import { getPaymentReview } from '@/lib/payment-review'
import { lazy, Suspense, useDeferredValue, useEffect, useRef, useState } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ArchiveRestore, Download, FilePlus2, Printer, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Loadable } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'
import { useApp } from '@/context/app-state'
import { ProcurementReviewPage } from '@/pages/procurement-review'
import { ProcurementSourcesPage } from '@/pages/procurement-sources'
import { ProcurementFinding } from '@/components/procurement-finding'
import { LocalCoverage } from '@/components/local-coverage'
import { TenderReviewPage } from '@/pages/tender-review'
import { TenderResults } from '@/components/tender-results'
import { getTenderReview } from '@/lib/tender-review'
import { getContractReview } from '@/lib/contract-review'
import { ContractResults } from '@/components/contract-results'
import { ContractReviewPage } from '@/pages/contract-review'
import { BudgetReviewPage } from '@/pages/budget-review'
import { LocalReviewExport } from '@/components/local-review-export'
import { BudgetResults } from '@/components/budget-results'
import { getBudgetReview } from '@/lib/budget-review'
import { CASE_STATUS, clearLocalDraft, forgetDeletedDraft, isCaseDetail, isCaseList, jsonRequest, localRequest, uuid, type CaseDetail, type CaseStatus, type LocalHealth } from '@/lib/local-workspace'

const LocalReviewPage = lazy(() => import('@/pages/local-review').then(m => ({ default: m.LocalReviewPage })))
const LocalReviewComparisonPage = lazy(() => import('@/pages/local-review-comparison').then(m => ({ default: m.LocalReviewComparisonPage })))

const dateText = (value: string) => new Date(value).toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' })
function Status({ value }: { value: CaseStatus }) { return <Badge variant="outline" className={value === 'awaiting_documents' ? 'border-amber-300 text-amber-800 dark:text-amber-300' : value === 'closed' ? 'text-muted-foreground' : ''}>{CASE_STATUS[value]}</Badge> }
function NewLink({ children = 'Yeni inceleme' }: { children?: string }) { return <Link to="/satin-alma-inceleme" onClick={e => { if (!clearLocalDraft()) e.preventDefault() }}><FilePlus2 />{children}</Link> }
function LocalCases() {
  const [query, setQuery] = useState(''); const q = useDeferredValue(query)
  const [status, setStatus] = useState(''); const [offset, setOffset] = useState(0)
  const state = useApi<unknown>(`/api/operator/cases?q=${encodeURIComponent(q)}&limit=20&offset=${offset}${status ? `&status=${status}` : ''}`)
  const checked = { ...state, data: isCaseList(state.data) ? state.data : undefined, error: state.error ?? (state.data && !isCaseList(state.data) ? new Error('Dosyalar okunamadı.') : undefined) }
  return <div className="mx-auto max-w-5xl space-y-5"><div className="flex flex-wrap items-center justify-between gap-3"><h1 className="local-display text-3xl">Kayıtlı incelemeler</h1><Button asChild><NewLink /></Button></div><div className="grid gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_200px]"><div><label htmlFor="case-search" className="mb-2 block text-xs font-medium">İnceleme ara</label><input id="case-search" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={query} onChange={e => { setQuery(e.target.value); setOffset(0) }} placeholder="Başlık veya not" /></div><div><label htmlFor="case-filter" className="mb-2 block text-xs font-medium">Durum</label><select id="case-filter" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={status} onChange={e => { setStatus(e.target.value); setOffset(0) }}><option value="">Tüm durumlar</option>{Object.entries(CASE_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div></div><Loadable state={checked} rows={5}>{data => <><p className="text-xs text-muted-foreground">{data.total} inceleme</p>{data.items.length ? <CaseRows data={data} /> : <p className="rounded-xl border border-dashed p-6 text-sm text-muted-foreground">Bu aramaya uygun kayıt yok.</p>}<div className="flex justify-end gap-2"><Button variant="outline" size="sm" disabled={!offset} onClick={() => setOffset(Math.max(0, offset-20))}>Önceki</Button><Button variant="outline" size="sm" disabled={offset+20 >= data.total} onClick={() => setOffset(offset+20)}>Sonraki</Button></div></>}</Loadable></div>
}

function Workflow({ data, reload }: { data: CaseDetail; reload: () => void }) {
  const { reviewer } = useApp(); const navigate = useNavigate()
  const [title, setTitle] = useState(data.title); const [status, setStatus] = useState<CaseStatus>(data.status); const [notes, setNotes] = useState(data.notes)
  const [busy, setBusy] = useState(false); const [error, setError] = useState('')
  async function save() {
    setBusy(true); setError('')
    try { await localRequest(`/api/operator/cases/${data.id}`, jsonRequest('PATCH', { title: title.trim(), status, notes, actor: reviewer || 'Yerel kullanıcı', expected_revision: data.revision })); reload() }
    catch (e) { setError(e instanceof Error ? e.message : 'Not kaydedilemedi.') }
    finally { setBusy(false) }
  }
  async function remove() {
    if (!window.confirm('Bu inceleme, kayıtları ve notları kayıtlı dosyalardan kaldırılacak. İndirilmiş yedekler etkilenmez. Silinsin mi?')) return
    setBusy(true); setError('')
    try { await localRequest(`/api/operator/cases/${data.id}?expected_revision=${data.revision}`, { method: 'DELETE' }); forgetDeletedDraft(data.id); navigate('/dosyalar') }
    catch (e) { setError(e instanceof Error ? e.message : 'Dosya silinemedi.'); setBusy(false) }
  }
  return <section className="space-y-4 rounded-xl border p-5"><h2 className="font-semibold">İnceleme takibi</h2><div className="grid gap-4 sm:grid-cols-[1fr_200px]"><div><label htmlFor="saved-case-title" className="mb-2 block text-sm">İnceleme adı</label><input id="saved-case-title" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={title} maxLength={180} onChange={e => setTitle(e.target.value)} /></div><div><label htmlFor="workflow-status" className="mb-2 block text-sm">Durum</label><select id="workflow-status" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={status} onChange={e => setStatus(e.target.value as CaseStatus)}>{Object.entries(CASE_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div></div><div><label htmlFor="workflow-notes" className="mb-2 block text-sm">Notlar ve izlenecek adımlar</label><textarea id="workflow-notes" className="min-h-28 w-full rounded-md border bg-background px-3 py-2 text-sm" value={notes} maxLength={4000} onChange={e => setNotes(e.target.value)} placeholder="Hangi belge istendi, hangi kayıt kontrol edilecek?" /></div><div className="flex flex-wrap justify-between gap-3"><Button onClick={save} disabled={busy || !title.trim()}>Durum ve notları kaydet</Button><Button variant="ghost" onClick={remove} disabled={busy} className="text-destructive"><Trash2 />İncelemeyi sil</Button></div>{error && <div role="alert" className="space-y-2 text-sm text-destructive"><p>{error}</p><button onClick={reload} className="underline">Güncel kaydı yükle</button><p className="text-xs">Yüklemeden önce kaydedilmemiş notlarınızı kopyalayın.</p></div>}</section>
}
function CaseContent({ data, reload }: { data: CaseDetail; reload: () => void }) {
  const result = data.snapshot.result; const tender = getTenderReview(result); const contract = getContractReview(result); const payment = getPaymentReview(result); const budget = getBudgetReview(result); const [active, setActive] = useState(result.findings[0]?.id || '')
  const finding = commonFindings(result).find(f => f.id === active) || commonFindings(result)[0]
  const legacyStates = mayHaveDefaultedStates(data.snapshot.app_version) && (Boolean(payment) || contract?.input.contracts.some(c => c.increases.length > 0) || (['invoices', 'payments', 'orders', 'invoice_lines', 'receipt_lines'] as const).some(table => (data.snapshot.input[table]?.length ?? 0) > 0))
  return <div className="space-y-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><h1 className="local-display break-words text-3xl">{data.title}</h1><p className="mt-2 text-xs text-muted-foreground">Kaydedildi: {dateText(data.created_at)} · Sürüm {data.revision}</p></div><Status value={data.status} /></div><div className="flex flex-wrap gap-2"><Button asChild variant="outline"><a href={`/api/operator/cases/${data.id}/report`} target="_blank" rel="noreferrer"><Printer />Yazdır / PDF kaydet</a></Button><Button asChild variant="outline"><Link to={`${budget ? '/yillik-alim-siniri' : payment ? '/odeme-mutabakat' : contract ? '/sozlesme-inceleme' : tender ? '/ihale-inceleme' : '/satin-alma-inceleme'}?saved=${data.id}`}>Kayıtları yeniden incele</Link></Button></div><p className="rounded-lg bg-muted/40 p-4 text-sm leading-relaxed">Kaydedildiği andaki ön inceleme gösteriliyor. “Kapatıldı” durumu hukuki uygunluk kararı değildir.{data.current_compatible === false ? ' Kaynak veya uygulama sürümü değişti; güncel kontrol için kayıtları yeniden inceleyin.' : ''}{data.origin === 'backup' ? ' Bu dosya bir yedekten aktarıldı.' : ''}</p>{legacyStates && <p className="rounded-lg border p-4 text-sm leading-relaxed" data-testid="legacy-state-origin">{LEGACY_STATE_NOTICE}</p>}{tender && <TenderResults value={tender} />}{contract && <ContractResults value={contract} />}{payment && <PaymentResults value={payment} />}{budget && <BudgetResults value={budget} />}{(!tender&&!contract&&!payment&&!budget||getProcessReview(result))&&<ReviewProgress result={result} saved />}<ProcessReviewPanel result={result} /><ProcessRagPanel result={result} /><RagRationalePanel result={result} /><ModelRationalePanel result={result} /><Workflow key={data.revision} data={data} reload={reload} /><LocalReviewExport key={data.snapshot_sha256} data={data} />{finding ? <section className="space-y-4"><label className="block text-sm font-medium" htmlFor="saved-finding">Gösterilecek bulgu</label><select id="saved-finding" className="w-full rounded-md border bg-background px-3 py-2 text-sm" value={finding.id} onChange={e => setActive(e.target.value)}>{commonFindings(result).map(f => <option key={f.id} value={f.id}>{f.title}</option>)}</select>{finding.recordFinding ? <ProcurementFinding finding={finding.recordFinding} result={result} /> : <ProcessFindingDetail finding={finding.processFinding!} review={getProcessReview(result)!} />}</section> : !tender && !contract && !payment && !budget && <p className="rounded-xl border p-5 text-sm">İnceleme bulgusu oluşmadı. Bu sonuç bütün işlemlerin uygun olduğunu göstermez.</p>}<details className="rounded-xl border p-5"><summary className="cursor-pointer text-sm font-medium">İşlem geçmişi</summary><ol className="mt-4 space-y-3">{data.history.map(e => <li key={e.revision} className="border-l-2 pl-4 text-sm"><p>{e.kind === 'saved' ? 'İnceleme kaydedildi' : e.kind === 'restored' ? 'Yedekten aktarıldı' : 'Durum ve notlar güncellendi'}</p><p className="mt-1 text-xs text-muted-foreground">{dateText(e.at)} · {e.actor}</p></li>)}</ol></details></div>
}
function LocalCasePage() {
  const { identity = '' } = useParams(); const state = useApi<unknown>(uuid(identity) ? `/api/operator/cases/${identity}` : null)
  const checked = { ...state, data: isCaseDetail(state.data) ? state.data : undefined, error: state.error ?? (!uuid(identity) || state.data && !isCaseDetail(state.data) ? new Error('İnceleme dosyası okunamadı.') : undefined) }
  return <div className="mx-auto max-w-5xl"><Link to="/dosyalar" className="mb-5 inline-block text-sm underline underline-offset-4">Kayıtlı dosyalara dön</Link><Loadable state={checked} rows={6}>{data => <CaseContent key={data.id} data={data} reload={state.reload} />}</Loadable></div>
}

function LocalHelp() {
  const state = useApi<LocalHealth>('/api/operator/health'); const { reviewer, setReviewer } = useApp()
  const { hash } = useLocation()
  useEffect(() => {
    if (hash === '#yerel-model') document.getElementById('yerel-model')?.scrollIntoView({ block: 'center' })
  }, [hash])
  const file = useRef<HTMLInputElement | null>(null)
  const [preview, setPreview] = useState<{ preview_id: string; new: number; existing: number; conflicts: number; total: number }>()
  const [busy, setBusy] = useState(false); const [message, setMessage] = useState(''); const [error, setError] = useState('')
  async function backup() {
    setBusy(true); setError('')
    try { const r = await fetch('/api/operator/backup'); if (!r.ok) throw new Error('Yedek hazırlanamadı. Depolama durumunu kontrol edin.'); const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = `satinalma-yedek-${new Date().toISOString().slice(0, 10)}.json.gz`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1500) }
    catch (e) { setError(e instanceof Error ? e.message : 'Yedek indirilemedi.') } finally { setBusy(false) }
  }
  async function loadBackup(selected: File) {
    setBusy(true); setError(''); setMessage(''); setPreview(undefined)
    try { const form = new FormData(); form.append('file', selected); const p = await localRequest<{ preview_id: string; new: number; existing: number; conflicts: number; total: number; overwrites_existing: boolean }>('/api/operator/backup/preview', { method: 'POST', body: form }); if (!uuid(p.preview_id) || p.overwrites_existing !== false || ![p.new, p.existing, p.conflicts, p.total].every(v => Number.isSafeInteger(v) && v >= 0) || p.new+p.existing+p.conflicts !== p.total) throw new Error('Yedek önizlemesi doğrulanamadı.'); setPreview(p) }
    catch (e) { setError(e instanceof Error ? e.message : 'Yedek okunamadı.') } finally { setBusy(false) }
  }
  async function restore() {
    if (!preview) return
    setBusy(true); setError('')
    try { const r = await localRequest<{ added: number; skipped: number; overwritten: number }>('/api/operator/backup/restore', jsonRequest('POST', { preview_id: preview.preview_id })); if (r.overwritten !== 0) throw new Error('Geri yükleme sonucu doğrulanamadı.'); setMessage(`${r.added} inceleme eklendi. ${r.skipped} mevcut inceleme korundu.`); setPreview(undefined); state.reload() }
    catch (e) { setError(e instanceof Error ? e.message : 'Yedek yüklenemedi.') } finally { setBusy(false) }
  }
  return <div className="mx-auto max-w-4xl space-y-6"><h1 className="local-display text-3xl">Yardım ve yedekleme</h1><LocalCoverage /><section id="yerel-model" className="space-y-3"><LocalModelStatus /><p className="text-sm leading-7 text-muted-foreground">Ollama uygulamasını açın. Yazılı açıklamalar için gemma4:12b-it-q4_K_M modeli kurulu olmalı. Model yoksa Ollama içinde ekleyin. Ardından “Model durumunu yenile” ile bağlantıyı kontrol edin. Model bulunması, üretimin veya metnin doğruluğunun garantisi değildir.</p></section><section className="space-y-3 rounded-xl border p-5"><h2 className="font-semibold">Dosyanızı nasıl hazırlarsınız?</h2><p className="text-sm leading-7 text-muted-foreground">Boş Excel şablonundaki açıklamaları izleyin. Sipariş, fatura, ödeme ve kabul kayıtlarını ilgili sayfalara ekleyin. Kayıt kimliklerini ve bağlantıları koruyun. Formülleri sabit değer olarak aktarın.</p><div className="flex flex-wrap gap-3"><Button asChild variant="outline"><a href="/api/procurement-legal/templates/blank"><Download />Boş Excel şablonu</a></Button><Button asChild variant="outline"><a href="/api/procurement-legal/templates/example"><Download />Doldurulmuş örnek</a></Button></div><p className="text-xs text-muted-foreground">Excel veya JSON · En fazla 1 MB dosya · Her ana tabloda en fazla 200, her kalem tablosunda 400 kayıt. Büyük aktarımları ayrı gruplar halinde inceleyin.</p></section><section className="space-y-3 rounded-xl border p-5"><h2 className="font-semibold">Yıllık alım sınırı için ayrı kayıtlar</h2><p className="text-sm leading-7 text-muted-foreground">Yıllık alım ekranındaki Excel şablonunu kullanın. Bütçe sahibi, yıl ve alım türü bazında onaylı toplam ödenekleri, yılbaşından tam giderleri ve Kurul görüşlerini hazırlayın. Eksik geçmişte aykırılık sonucu çıkarılmaz.</p><Button asChild variant="outline"><Link to="/yillik-alim-siniri">Yıllık alım sınırını aç</Link></Button></section><section className="space-y-4 rounded-xl border p-5"><h2 className="font-semibold">İncelemelerinizi yedekleyin</h2><p className="text-sm leading-7 text-muted-foreground">Yedek; kayıtlı incelemeleri, notları ve işlem geçmişini içerir. Güvendiğiniz bir klasörde saklayın. Yedek yükleme mevcut incelemelerin üzerine yazmaz; yalnız yeni dosyaları ekler.</p><div className="flex flex-wrap gap-3"><Button variant="outline" disabled={busy} onClick={backup}><Download />Yedek indir</Button><Button variant="outline" disabled={busy} onClick={() => file.current?.click()}><ArchiveRestore />Yedek dosyası seç</Button><input ref={file} className="sr-only" type="file" accept=".gz,application/gzip" aria-label="İnceleme yedeği" onChange={e => { const chosen = e.target.files?.[0]; e.target.value = ''; if (chosen) void loadBackup(chosen) }} /></div>{preview && <div className="space-y-3 rounded-lg bg-muted/50 p-4 text-sm"><p>{preview.total} inceleme: {preview.new} yeni, {preview.existing} zaten kayıtlı, {preview.conflicts} farklı sürümü mevcut.</p><p className="text-xs text-muted-foreground">Mevcut dosyalar ve notlar korunur. Yedekten yalnız yeni incelemeler eklenecek.</p><Button disabled={busy || !preview.new} onClick={restore}>{preview.new} yeni incelemeyi ekle</Button></div>}{message && <p role="status" className="text-sm text-teal-800 dark:text-teal-300">{message}</p>}{error && <p role="alert" className="text-sm text-destructive">{error}</p>}</section><section className="space-y-4 rounded-xl border p-5"><h2 className="font-semibold">Bu bilgisayardaki uygulama</h2>{state.data ? <><p className="text-sm">Sürüm {state.data.version} · {state.data.saved_cases} kayıtlı inceleme</p><p className="text-sm">Mevzuat dosyaları: {state.data.sources.ready ? 'Okunabiliyor' : 'Doğrulanamadı'}</p><p className="break-all text-xs text-muted-foreground">Kayıt klasörü: {state.data.storage_path}</p></> : <p className="text-sm text-muted-foreground">{state.loading ? 'Durum kontrol ediliyor…' : 'Uygulama durumuna erişilemedi.'}</p>}<div><label className="mb-2 block text-sm" htmlFor="local-reviewer">Notlarda kullanılacak ad</label><input id="local-reviewer" value={reviewer} maxLength={120} className="w-full max-w-sm rounded-md border bg-background px-3 py-2 text-sm" onChange={e => setReviewer(e.target.value)} placeholder="Yerel kullanıcı" /><p className="mt-2 text-xs text-muted-foreground">Bu ad kullanıcı beyanıdır; giriş hesabı veya uzman kimliği değildir.</p></div><p className="text-xs leading-6 text-muted-foreground">Kayıt ve süreç hesapları için internet bağlantısı veya yerel model gerekmez. Yazılı LLM açıklamaları yerel model gerektirir. Mevzuat bağlantısını açmak internet kullanır. Kaynakların okunabilmesi, bütün mevzuatın güncel olduğunun veya işlemlerin hukuken doğrulandığının göstergesi değildir.</p></section></div>
}

export function LocalApplication() {
  return <Routes><Route element={<LocalShell />}><Route index element={<LocalHome />} /><Route path="satin-alma-inceleme" element={<ProcurementReviewPage operatorMode />} /><Route path="ihale-inceleme" element={<TenderReviewPage />} /><Route path="sozlesme-inceleme" element={<ContractReviewPage />} /><Route path="odeme-mutabakat" element={<PaymentReviewPage />} /><Route path="yillik-alim-siniri" element={<BudgetReviewPage />} /><Route path="degerlendirme/karsilastir" element={<Suspense fallback={<p className="p-5 text-sm">Karşılaştırma açılıyor…</p>}><LocalReviewComparisonPage /></Suspense>} /><Route path="degerlendirme" element={<Suspense fallback={<p className="p-5 text-sm">Değerlendirme açılıyor…</p>}><LocalReviewPage /></Suspense>} /><Route path="dosyalar" element={<LocalCases />} /><Route path="dosyalar/:identity" element={<LocalCasePage />} /><Route path="mevzuat" element={<ProcurementSourcesPage localMode />} /><Route path="yardim" element={<LocalHelp />} /><Route path="*" element={<Navigate to="/" replace />} /></Route></Routes>
}
