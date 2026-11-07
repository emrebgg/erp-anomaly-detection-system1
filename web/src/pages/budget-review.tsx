import { ModelRationalePanel } from '@/components/model-rationale-panel'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { BudgetResults } from '@/components/budget-results'
import { LocalCaseActions } from '@/components/local-case-actions'
import { isReviewResult, type ReviewResult } from '@/lib/procurement-legal'
import { BudgetImportError, getBudgetDraft, keepBudgetDraft, getBudgetReview, isBudgetInput, previewBudgetFile, type BudgetInput, type ImportIssue } from '@/lib/budget-review'
import { isCaseDetail, jsonRequest, localRequest, uuid } from '@/lib/local-workspace'

const field = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const categories = { goods: 'Mal', services: 'Hizmet', works: 'Yapım' }

export function BudgetReviewPage() {
  const [params] = useSearchParams(); const requested = params.get('saved') || ''
  return <BudgetReviewForm key={requested} requested={requested} />
}

function BudgetReviewForm({ requested }: { requested: string }) {
  const remembered = getBudgetDraft()
  const [input, setInput] = useState<BudgetInput | undefined>(remembered.input)
  const [result, setResult] = useState<ReviewResult | undefined>(remembered.result)
  const [fileName, setFileName] = useState(remembered.fileName)
  const [savedId, setSavedId] = useState<string | undefined>(remembered.savedId)
  const [useModel, setUseModel] = useState(false); const [busy, setBusy] = useState(false); const [loading, setLoading] = useState(!!requested && uuid(requested))
  const [error, setError] = useState(requested && !uuid(requested) ? 'Kayıt kimliği okunamadı.' : ''); const [issues, setIssues] = useState<ImportIssue[]>([])
  const [notice, setNotice] = useState('')
  const request = useRef<AbortController | null>(null); const generation = useRef(0)
  useEffect(() => { keepBudgetDraft({ input, result, fileName, savedId }) }, [input,result,fileName,savedId])
  useEffect(() => () => { generation.current++; request.current?.abort() }, [])
  useEffect(() => {
    if (!input || savedId) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn); return () => window.removeEventListener('beforeunload', warn)
  }, [input,savedId])
  useEffect(() => {
    if (!requested || !uuid(requested)) return
    const controller = new AbortController(); const current = ++generation.current; request.current?.abort(); request.current = controller
    localRequest<unknown>('/api/operator/cases/'+requested, { signal: controller.signal }).then(value => {
      if (current !== generation.current) return
      if (!isCaseDetail(value)) throw new Error('Kaydedilmiş dosya doğrulanamadı.')
      const budget = getBudgetReview(value.snapshot.result)
      if (!budget) throw new Error('Bu kayıt yıllık ödenek incelemesi içermiyor.')
      applyReplacement({ ...budget.input, provider: 'template' }, value.title+' · yeniden inceleme', current)
    }).catch(e => { if (!controller.signal.aborted && current === generation.current) setError(e instanceof Error ? e.message : 'Kayıt okunamadı.') })
      .finally(() => { if (current === generation.current) setLoading(false) })
    return () => controller.abort()
  }, [requested])
  function beginReplacement() {
    request.current?.abort(); const controller = new AbortController(); request.current = controller
    const current = ++generation.current; setError(''); setIssues([]); setNotice(''); setLoading(true)
    return { controller, current }
  }
  function applyReplacement(next: BudgetInput, name: string, current: number) {
    if (current !== generation.current) return
    if (input && !savedId && !window.confirm('Kaydedilmemiş yıllık alım incelemesi yerine yeni kayıtlar açılsın mı?')) {
      setNotice('Yeni kayıtlar uygulanmadı. Mevcut çalışma korundu.'); return
    }
    setInput(next); setResult(undefined); setSavedId(undefined); setFileName(name); setUseModel(false); setNotice('')
  }
  async function load(file: File) {
    const {controller,current} = beginReplacement()
    try { const preview = await previewBudgetFile(file, controller.signal); if (!controller.signal.aborted) applyReplacement(preview.input, file.name, current) }
    catch (e) { if (!controller.signal.aborted && current === generation.current) { setError(e instanceof BudgetImportError ? e.message : 'Dosya okunamadı. Şablonu ve bağlantıyı kontrol edin.'); setIssues(e instanceof BudgetImportError ? e.issues : []) } }
    finally { if (current === generation.current) setLoading(false) }
  }
  async function loadExample() {
    const {controller,current} = beginReplacement()
    try { const value = await localRequest<unknown>('/api/operator/budgets/example', { signal: controller.signal }); if (!isBudgetInput(value)) throw new Error('Örnek doğrulanamadı.'); if (!controller.signal.aborted) applyReplacement(value, 'Doldurulmuş sentetik örnek', current) }
    catch (e) { if (!controller.signal.aborted && current === generation.current) setError(e instanceof Error ? e.message : 'Örnek okunamadı.') }
    finally { if (current === generation.current) setLoading(false) }
  }
  async function start() {
    if (!input || busy || loading) return
    const controller = new AbortController(); request.current?.abort(); request.current = controller; const current = ++generation.current
    setBusy(true); setError(''); setResult(undefined); setSavedId(undefined)
    try {
      const value = await localRequest<unknown>('/api/operator/budgets/review', { ...jsonRequest('POST', { ...input, provider: useModel ? 'ollama' : 'template' }), signal: controller.signal })
      if (!isReviewResult(value) || !getBudgetReview(value)) throw new Error('İnceleme sonucu ve kaynak bağlantıları doğrulanamadı.')
      if (current === generation.current) setResult(value)
    } catch (e) { if (!controller.signal.aborted && current === generation.current) setError(e instanceof Error ? e.message : 'İnceleme tamamlanamadı.') }
    finally { if (current === generation.current) setBusy(false) }
  }
  function changeContext(patch: Partial<BudgetInput['context']>) {
    if (!input) return
    setInput({ ...input, context: { ...input.context, ...patch } }); setResult(undefined); setSavedId(undefined)
  }
  function download() {
    if (!input) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(input,null,2)], { type: 'application/json' })); const a = document.createElement('a'); a.href = url; a.download = 'yillik-alim.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url),1000)
  }
  const budget = result ? getBudgetReview(result) : undefined
  return <div className="mx-auto max-w-5xl space-y-6">
    <div><h1 className="local-display text-3xl">Yıllık alım sınırı</h1><p className="mt-3 text-sm leading-7 text-muted-foreground">21/f ve 22/d harcamalarını bütçe sahibi, alım türü ve tarihine göre inceleyin. Yüzde 10, düşük ödenek koşulları ve Kurul görüşü birlikte değerlendirilir.</p></div>
    <section className="space-y-4 rounded-xl border bg-card p-5"><h2 className="font-semibold">Yıllık kayıtları hazırlayın</h2><p className="text-sm leading-7 text-muted-foreground">Şablona onaylı toplam ödenekleri, yılbaşından itibaren gider hareketlerini ve varsa Kurul kararlarını girin. Mal, hizmet ve yapımı ayrı gruplarda tutun. Bağımsız bütçeleri birleştirmeyin.</p>
      <details className="text-sm leading-7"><summary className="cursor-pointer font-medium">Tutarları ve kapsamı nasıl belirtmeliyim?</summary><div className="mt-3 space-y-3 text-muted-foreground"><p>Ödenek satırına artış farkını değil, o tarihte geçerli onaylı toplam ödeneği yazın. Harcamalar TRY ve KDV hariç olmalı; her satırın gerçek ERP gider anahtarı tekil olmalıdır. Bir hastanenin harcama birimi olması, bağımsız bütçe sahibi olduğunu tek başına göstermez. Bütçe sınırını ve bütün bağlı birimlerin yılbaşından tam kayıtlarını belgeyle değerlendirin.</p><p>Genel temsil/ağırlama etiketi yıllık hesaptan çıkarılmak için yeterli değildir. Yalnız temsil/ağırlama kapsamındaki konaklama, seyahat ve iaşe giderlerinde türü ve istisna dayanağını ayrıca yazın. Diğer temsil giderleri parasal hesaba dahildir; tür veya belge dayanağı eksikse çekimser kalınır. Bu istisna 21/f için uygulanmaz.</p><p>Kurul görüşünde izin verilen karşılaştırılabilir yıllık toplamı ve belge kapsamını belirtin. Görüş tutarı harcamadan düşülmez. Aynı gün karar veya ödenek değişikliği varsa öncelik ancak belgeye dayalı sırayla belirlenir. Eksik bilgi, özel rejim veya doğrulanmamış eski limitlerde hukuki sonuç üretilmez.</p><p><Link to="/mevzuat" className="underline">4734 m.62/ı, Tebliğ ve tarihli standart limitlerin resmî kaynaklarını açın.</Link></p></div></details>
      <div className="flex flex-wrap gap-3"><Button asChild variant="outline"><a href="/api/operator/budgets/templates/blank">Boş Excel şablonu</a></Button><Button asChild variant="outline"><a href="/api/operator/budgets/templates/example">Doldurulmuş Excel örneği</a></Button><Button variant="outline" disabled={busy || loading} onClick={loadExample}>Örnekle dene</Button></div>
      <label className="block space-y-2 text-sm font-medium"><span>Yıllık alım dosyası</span><input type="file" accept=".xlsx,.json" disabled={busy || loading} className={field} onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; if (file) void load(file) }} /></label><p className="text-xs leading-6 text-muted-foreground">Excel veya JSON · En fazla 1 MiB. Tam yıllık grupların bütünlüğünü koruyun; eksik geçmişte aykırılık sonucu çıkarılmaz.</p>
      {loading && <p role="status" className="text-sm">Yeni kayıtlar doğrulanıyor. Mevcut çalışma, geçerli kayıtlar yüklenip değişimi onaylayana kadar korunur.</p>}
    </section>
    {notice && <p role="status" className="rounded-lg border p-4 text-sm">{notice}</p>}
    {error && <div role="alert" className="space-y-3 rounded-xl border border-destructive/30 bg-destructive/5 p-4"><p className="text-sm font-medium">{error}</p>{issues.length > 0 && <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr><th>Sayfa / kayıt</th><th>Satır</th><th>Alan</th><th>Açıklama</th></tr></thead><tbody>{issues.map((i,n) => <tr key={n}><td className="p-2">{i.sheet}</td><td>{i.row}</td><td className="break-all">{i.field}</td><td>{i.message}</td></tr>)}</tbody></table></div>}</div>}
    {input && <fieldset disabled={busy || loading} className="min-w-0 space-y-4 rounded-xl border p-5"><div className="flex flex-wrap items-start justify-between gap-2"><div><h2 className="font-semibold">{fileName || 'Yüklenen kayıtlar'}</h2><p className="mt-2 text-sm">{input.scopes.length} bütçe grubu · {input.scopes.reduce((n,s)=>n+s.spending.length,0)} gider hareketi · {input.scopes.reduce((n,s)=>n+s.opinions.length,0)} görüş kaydı</p></div><Badge variant="outline">{input.context.data_origin === 'user_supplied' ? 'Kullanıcının kayıtları' : 'Örnek / sentetik veri'}</Badge></div>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-2">Bütçe sahibi</th><th>Yıl</th><th>Alım türü</th><th>Gider</th><th>Ödenek kaydı</th></tr></thead><tbody>{input.scopes.map(s => <tr key={s.id} className="border-t"><td className="break-all p-2">{s.budget_owner_id}</td><td>{s.year}</td><td>{categories[s.category]}</td><td>{s.spending.length}</td><td>{s.appropriations.length}</td></tr>)}</tbody></table></div>
      <details><summary className="cursor-pointer text-sm font-medium">Kurum ve mevzuat kapsamı</summary><div className="mt-4 grid gap-4 sm:grid-cols-2">
        <label className="space-y-2 text-sm"><span>Denetim tarihi</span><input type="date" className={field} value={input.context.audit_date} disabled={busy} onChange={e => changeContext({ audit_date: e.target.value })} /></label>
        <label className="space-y-2 text-sm"><span>Ülke kapsamı</span><select className={field} value={input.context.country} disabled={busy} onChange={e => changeContext({ country: e.target.value as BudgetInput['context']['country'] })}><option value="unknown">Bilinmiyor</option><option value="TR">Türkiye</option><option value="foreign">Yabancı ülke</option></select></label>
        <label className="space-y-2 text-sm"><span>Kurum türü</span><select className={field} value={input.context.institution_type} disabled={busy} onChange={e => { const type = e.target.value as BudgetInput['context']['institution_type']; changeContext({ institution_type: type, ...(['private_hospital','private_company'].includes(type) ? { budget_scope: 'exempt' as const } : {}) }) }}><option value="unknown">Bilinmiyor</option><option value="public_hospital">Kamu hastanesi</option><option value="public_entity">Kamu kurumu</option><option value="private_hospital">Özel hastane</option><option value="private_company">Özel işletme</option></select></label>
        <label className="space-y-2 text-sm"><span>Kamu ihale kapsamı</span><select className={field} value={input.context.procurement_scope} disabled={busy} onChange={e => changeContext({ procurement_scope: e.target.value as BudgetInput['context']['procurement_scope'] })}><option value="unknown">Bilinmiyor</option><option value="included">Dahil olduğu beyan edildi</option><option value="exempt">Kapsam dışında</option></select></label>
        <label className="space-y-2 text-sm sm:col-span-2"><span>Kurum kapsam dayanağı</span><input className={field} value={input.context.scope_reference} maxLength={500} disabled={busy} onChange={e => changeContext({ scope_reference: e.target.value })} /></label>
      </div></details>
      <label className="flex items-start gap-2 text-sm leading-6"><input type="checkbox" checked={useModel} disabled={busy} onChange={e => setUseModel(e.target.checked)} className="mt-1" />Yerel model mevzuat dayanağını ve belge önceliğini seçsin</label><p className="text-xs leading-6 text-muted-foreground">Model kullanılamazsa kaynaklı gerekçe korunur. Her bulguda modelin kullanıldığı kapsam gösterilir.</p>
      <div className="flex flex-wrap gap-3"><Button disabled={busy || loading} onClick={start}>{busy ? 'İnceleniyor…' : 'İncelemeyi başlat'}</Button><Button variant="outline" disabled={busy} onClick={download}>Bu kayıtları JSON indir</Button></div>
    </fieldset>}
    {budget && result && <><BudgetResults key={budget.review_sha256} value={budget} />{!loading && <><ModelRationalePanel key={`draft:${result.review_session_id ?? result.analysis_sha256}`} result={result} onUpdated={next => { setResult(next); setSavedId(undefined) }} /><LocalCaseActions key={budget.review_sha256} result={result} title={fileName || 'Yıllık alım incelemesi'} savedId={savedId} onSaved={setSavedId} /></>}</>}
  </div>
}
