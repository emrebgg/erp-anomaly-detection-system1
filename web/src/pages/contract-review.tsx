import { ModelRationalePanel } from '@/components/model-rationale-panel'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { LocalCaseActions } from '@/components/local-case-actions'
import { ContractResults } from '@/components/contract-results'
import { Loadable } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'
import { isReviewResult, type ReviewResult } from '@/lib/procurement-legal'
import { blankContract, blankContractInput, getContractReview, isContractInput, type Contract, type ContractInput, type Increase, type Transfer } from '@/lib/contract-review'
import { jsonRequest, localRequest, uuid } from '@/lib/local-workspace'

const field = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const unknown = { unknown: 'Bilinmiyor' }
const conditions = { unknown: 'Bilinmiyor', met: 'Belgeye göre sağlandığı bildirildi', not_met: 'Belgeye göre sağlanmadığı bildirildi' }
const scope = { ...unknown, included: 'Dahil olduğu beyan edildi', exempt: 'Kapsam dışında' }
function TextField({ label, value, onChange, type = 'text' }: { label: string; value?: string; onChange: (v: string) => void; type?: string }) {
  return <label className="min-w-0 space-y-2 text-sm"><span>{label}</span><input aria-label={label} className={field} type={type} value={value || ''} maxLength={240} onChange={e => onChange(e.target.value)} /></label>
}
function SelectField({ label, value, options, onChange }: { label: string; value: string; options: Record<string, string>; onChange: (v: string) => void }) {
  return <label className="min-w-0 space-y-2 text-sm"><span>{label}</span><select aria-label={label} className={field} value={value} onChange={e => onChange(e.target.value)}>{Object.entries(options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
}
function ContractFields({ value: c, onChange }: { value: Contract; onChange: (v: Contract) => void }) {
  const change = (patch: Partial<Contract>) => onChange({ ...c, ...patch })
  const increase = (i: number, patch: Partial<Increase>) => change({ increases: c.increases.map((r, index) => index === i ? { ...r, ...patch } : r) })
  const transfer = (i: number, patch: Partial<Transfer>) => change({ transfers: c.transfers.map((r, index) => index === i ? { ...r, ...patch } : r) })
  return <div className="space-y-6">
    <div className="grid gap-4 sm:grid-cols-2">
      <TextField label="Sözleşme kimliği" value={c.id} onChange={v => change({ id: v })} />
      <TextField label="Sözleşme tarihi" type="date" value={c.contract_date} onChange={v => change({ contract_date: v })} />
      <TextField label="Asıl sözleşme referansı" value={c.reference} onChange={v => change({ reference: v })} />
      <SelectField label="4735 sözleşme kapsamı" value={c.contract_scope} options={scope} onChange={v => change({ contract_scope: v })} />
      <TextField label="4735 kapsam dayanağı" value={c.scope_reference} onChange={v => change({ scope_reference: v })} />
      <SelectField label="Alım yöntemi" value={c.procurement_method} options={{ ...unknown, tender: 'İhale', direct: 'Doğrudan temin' }} onChange={v => change({ procurement_method: v })} />
      <SelectField label="Alım konusu" value={c.subject} options={{ ...unknown, goods: 'Mal', services: 'Hizmet', construction: 'Yapım' }} onChange={v => change({ subject: v })} />
      <SelectField label="Sözleşme bedel türü" value={c.pricing} options={{ ...unknown, unit_price: 'Birim fiyat', lump_sum: 'Götürü bedel', mixed: 'Karma bedel' }} onChange={v => change({ pricing: v })} />
      <TextField label="İlk sözleşme bedeli" value={c.amount} onChange={v => change({ amount: v })} />
      <TextField label="Sözleşme para birimi" value={c.currency} onChange={v => change({ currency: v.toUpperCase() })} />
      <SelectField label="Tutarların karşılaştırma esası" value={c.amount_basis} options={{ ...unknown, original_contract_prices_excluding_vat: 'Sözleşme fiyatlarıyla; KDV ve fiyat farkı hariç', other: 'Farklı esas / netleştirilmedi' }} onChange={v => change({ amount_basis: v })} />
      <SelectField label="Özel / geçici rejim" value={c.special_regime} options={{ ...unknown, none_declared: 'Bulunmadığı beyan edildi', present: 'Özel / geçici rejim var' }} onChange={v => change({ special_regime: v })} />
    </div>
    <div className="space-y-4"><h3 className="font-semibold">İş artışı kararları</h3><p className="text-xs leading-6 text-muted-foreground">Her kararın artış tutarını ayrı girin. Son toplam sözleşme bedelini girmeyin. İş eksilişini veya fiyat farkını bu tutarlardan düşmeyin. Yalnız onaylı pozitif artışlar biriktirilir; taslak ve iptal kayıtları toplama alınmaz.</p>
      {c.increases.map((r, i) => <div key={i} className="space-y-4 rounded-lg border bg-muted/20 p-4"><div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Artış kimliği" value={r.id} onChange={v => increase(i, { id: v })} /><TextField label="Artış karar tarihi" type="date" value={r.decision_date} onChange={v => increase(i, { decision_date: v })} />
        <TextField label="Artış tutarı" value={r.amount} onChange={v => increase(i, { amount: v })} /><TextField label="Artış para birimi" value={r.currency} onChange={v => increase(i, { currency: v.toUpperCase() })} />
        <SelectField label="Artış durumu" value={r.status} options={{ proposed: 'Taslak / öneri', approved: 'Onaylı', cancelled: 'İptal' }} onChange={v => increase(i, { status: v as Increase['status'] })} />
        <TextField label="Artış karar referansı" value={r.reference} onChange={v => increase(i, { reference: v })} />
        {Object.entries({ unforeseen_necessity: 'Öngörülemeyen durum nedeniyle zorunluluk', within_original_project: 'Sözleşmeye esas proje içinde kalma', inseparable: 'Asıl işten idareye külfet olmadan ayrılamama', same_contractor: 'Aynı yükleniciye yaptırılma' }).map(([key, label]) => <SelectField key={key} label={label} value={r[key as keyof Increase]} options={conditions} onChange={v => increase(i, { [key]: v })} />)}
        <TextField label="Artış koşullarının belge dayanağı" value={r.conditions_reference} onChange={v => increase(i, { conditions_reference: v })} />
      </div><Button variant="ghost" size="sm" onClick={() => change({ increases: c.increases.filter((_, index) => index !== i) })}>Artış satırını kaldır</Button></div>)}
      <Button variant="outline" size="sm" disabled={c.increases.length >= 100} onClick={() => change({ increases: [...c.increases, { id: '', decision_date: '', amount: '', currency: c.currency, status: 'proposed', reference: '', unforeseen_necessity: 'unknown', within_original_project: 'unknown', inseparable: 'unknown', same_contractor: 'unknown', conditions_reference: '' }] })}>İş artışı ekle</Button>
      <label className="flex items-start gap-2 text-sm leading-6"><input type="checkbox" className="mt-1" checked={c.increases_complete} onChange={e => change({ increases_complete: e.target.checked })} />Bütün onaylı iş artışlarını eksiksiz aktardığımı beyan ediyorum.</label>
    </div>
    <div className="space-y-4"><h3 className="font-semibold">Sözleşme devirleri</h3><p className="text-xs leading-6 text-muted-foreground">Yazılı izin, zorunlu hal ve devralanın ilk ihale koşullarını belgeye göre belirtin. Üç yıllık devir geçmişi ayrıca incelenmelidir.</p>
      {c.transfers.map((r, i) => <div key={i} className="space-y-4 rounded-lg border bg-muted/20 p-4"><div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Devir kimliği" value={r.id} onChange={v => transfer(i, { id: v })} /><TextField label="Devir tarihi" type="date" value={r.transfer_date} onChange={v => transfer(i, { transfer_date: v })} />
        <TextField label="Devir belge referansı" value={r.reference} onChange={v => transfer(i, { reference: v })} />
        {Object.entries({ written_permission: 'İhale yetkilisinin yazılı izni', compulsory_reason: 'Zorunlu devir hali', initial_tender_qualifications: 'Devralanın ilk ihale koşullarını sağlaması' }).map(([key, label]) => <SelectField key={key} label={label} value={String(r[key as keyof Transfer])} options={conditions} onChange={v => transfer(i, { [key]: v })} />)}
        <TextField label="Yazılı izin tarihi" type="date" value={r.permission_date} onChange={v => transfer(i, { permission_date: v || undefined })} /><TextField label="Yazılı izin referansı" value={r.permission_reference} onChange={v => transfer(i, { permission_reference: v })} />
        <TextField label="Devir koşullarının belge dayanağı" value={r.conditions_reference} onChange={v => transfer(i, { conditions_reference: v })} />
      </div><Button variant="ghost" size="sm" onClick={() => change({ transfers: c.transfers.filter((_, index) => index !== i) })}>Devir satırını kaldır</Button></div>)}
      <Button variant="outline" size="sm" disabled={c.transfers.length >= 100} onClick={() => change({ transfers: [...c.transfers, { id: '', transfer_date: '', reference: '', written_permission: 'unknown', permission_reference: '', compulsory_reason: 'unknown', initial_tender_qualifications: 'unknown', conditions_reference: '' }] })}>Devir ekle</Button>
      <label className="flex items-start gap-2 text-sm leading-6"><input type="checkbox" className="mt-1" checked={c.transfer_documents_complete} onChange={e => change({ transfer_documents_complete: e.target.checked })} />Devir ve izin belgelerini eksiksiz aktardığımı beyan ediyorum.</label>
    </div>
  </div>
}
let draft: { key: string; input: ContractInput; result?: ReviewResult; savedId?: string } | undefined
function Workspace({ initial, identity = 'blank' }: { initial?: ContractInput; identity?: string }) {
  const navigate = useNavigate(), prior = draft?.key === identity ? draft : undefined
  const [input, setInput] = useState(prior?.input || initial || blankContractInput()), [result, setResult] = useState(prior?.result)
  const [savedId, setSavedId] = useState(prior?.savedId), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const file = useRef<HTMLInputElement>(null), review = result && getContractReview(result)
  const dirty = !savedId && JSON.stringify(input) !== JSON.stringify(blankContractInput())
  useEffect(() => { draft = { key: identity, input, result, savedId } }, [identity, input, result, savedId])
  useEffect(() => { if (!dirty) return; const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = '' }; window.addEventListener('beforeunload', warn); return () => window.removeEventListener('beforeunload', warn) }, [dirty])
  function change(next: ContractInput) { setInput(next); setResult(undefined); setSavedId(undefined); setError('') }
  function reset() { if (dirty && !window.confirm('Kaydedilmemiş çalışma yerine boş inceleme açılsın mı?')) return; draft = undefined; if (identity !== 'blank') navigate('/sozlesme-inceleme'); else change(blankContractInput()) }
  async function sample() {
    if (dirty && !window.confirm('Kaydedilmemiş çalışma yerine örnek açılsın mı?')) return
    setBusy(true); setError('')
    try { const value = await localRequest<unknown>('/api/operator/contracts/example'); if (!isContractInput(value)) throw Error('Örnek okunamadı.'); change(value) }
    catch (e) { setError(e instanceof Error ? e.message : 'Örnek açılamadı.') } finally { setBusy(false) }
  }
  async function upload(chosen: File) {
    if (dirty && !window.confirm('Kaydedilmemiş çalışma yerine yeni dosya açılsın mı?')) return
    setBusy(true); setError('')
    try { const body = new FormData(); body.append('file', chosen); const value = await localRequest<{ input: unknown }>('/api/operator/contracts/import-preview', { method: 'POST', body }); if (!isContractInput(value.input)) throw Error('Dosya alanları okunamadı.'); change(value.input) }
    catch (e) { setError(e instanceof Error ? e.message : 'Dosya açılamadı.') } finally { setBusy(false) }
  }
  async function run() {
    setBusy(true); setError(''); setResult(undefined); setSavedId(undefined)
    try { const value = await localRequest<unknown>('/api/operator/contracts/review', jsonRequest('POST', input)); if (!isReviewResult(value) || !getContractReview(value)) throw Error('Sözleşme sonucu ve kaynak bağlantıları doğrulanamadı.'); setResult(value) }
    catch (e) { setError(e instanceof Error ? e.message : 'İnceleme hazırlanamadı.') } finally { setBusy(false) }
  }
  const context = (key: keyof ContractInput['context'], value: string) => change({ ...input, context: { ...input.context, [key]: value } })
  return <div className="space-y-5"><p className="text-sm leading-7 text-muted-foreground">Birim fiyatlı mal ve hizmet sözleşmelerinde iş artışlarını birlikte inceleyin. Devir kararlarının yazılı izin ve yeterlik dayanaklarını görün. Belirsiz veya kapsam dışı işlemler ayrıca gösterilir.</p><Button variant="ghost" disabled={busy} onClick={reset}>Yeni sözleşme incelemesi</Button>
    {!result ? <fieldset disabled={busy} className="space-y-6 rounded-xl border p-5"><div className="flex flex-wrap gap-2"><Button variant="outline" onClick={sample}>Sözleşme örneğiyle dene</Button><Button variant="outline" onClick={() => file.current?.click()}>Sözleşme JSON dosyası yükle</Button><Button asChild variant="ghost"><a href="/api/operator/contracts/example">Örnek JSON indir</a></Button><input ref={file} type="file" className="sr-only" accept=".json,application/json" aria-label="Sözleşme aktarım dosyası" onChange={e => { const chosen = e.target.files?.[0]; e.target.value = ''; if (chosen) void upload(chosen) }} /></div><p className="text-xs text-muted-foreground">{input.context.data_origin === 'user_supplied' ? 'Kendi kayıtlarınız' : 'Örnek / sentetik veri'} · En fazla 40 sözleşme ve 400 artış/devir kaydı · 1 MB JSON</p>
      <div className="grid gap-4 sm:grid-cols-2"><SelectField label="Ülke" value={input.context.country} options={{ ...unknown, TR: 'Türkiye', foreign: 'Diğer ülke' }} onChange={v => context('country', v)} /><SelectField label="Kurum türü" value={input.context.institution_type} options={{ ...unknown, public_hospital: 'Kamu hastanesi', public_entity: 'Kamu kurumu', private_hospital: 'Özel hastane', private_company: 'Özel işletme' }} onChange={v => context('institution_type', v)} /><SelectField label="4734 kapsamı" value={input.context.procurement_scope} options={scope} onChange={v => context('procurement_scope', v)} /><TextField label="Kurum kapsam dayanağı" value={input.context.scope_reference} onChange={v => context('scope_reference', v)} /><TextField label="İnceleme tarihi" type="date" value={input.context.audit_date} onChange={v => context('audit_date', v)} /></div>
      {input.contracts.map((c, i) => <section key={i} className="space-y-4 rounded-lg border p-4"><h2 className="text-lg font-semibold">Sözleşme {i + 1}</h2><ContractFields value={c} onChange={next => change({ ...input, contracts: input.contracts.map((old, index) => index === i ? next : old) })} />{input.contracts.length > 1 && <Button variant="ghost" size="sm" onClick={() => change({ ...input, contracts: input.contracts.filter((_, index) => index !== i) })}>Sözleşmeyi kaldır</Button>}</section>)}
      <Button variant="outline" size="sm" disabled={input.contracts.length >= 40} onClick={() => change({ ...input, contracts: [...input.contracts, blankContract()] })}>Sözleşme ekle</Button>
      <div className="flex flex-wrap justify-between gap-4"><label className="flex max-w-lg items-start gap-2 text-sm leading-6"><input type="checkbox" className="mt-1" checked={input.provider === 'ollama'} onChange={e => change({ ...input, provider: e.target.checked ? 'ollama' : 'template' })} />Yerel model dayanak ve belge önceliğini seçsin</label><Button disabled={busy || input.contracts.some(c => !c.id.trim() || !c.contract_date || !c.amount)} onClick={run}>{busy ? 'İnceleniyor…' : 'Sözleşmeyi incele'}</Button></div>
    </fieldset> : <><Button variant="outline" onClick={() => setResult(undefined)}>Sözleşme verilerini düzenle</Button>{review && <ContractResults value={review} />}<ModelRationalePanel key={`draft:${result.review_session_id ?? result.analysis_sha256}`} result={result} onUpdated={next => { setResult(next); setSavedId(undefined) }} /><LocalCaseActions result={result} title={input.contracts[0].id} savedId={savedId} onSaved={setSavedId} /></>}
    {error && <p role="alert" className="rounded-lg border border-destructive/30 p-4 text-sm text-destructive">{error}</p>}
  </div>
}
export function ContractReviewPage() {
  const [params] = useSearchParams(), identity = params.get('saved')
  const state = useApi<{ contract_input?: unknown }>(identity && uuid(identity) ? `/api/operator/cases/${identity}/input` : null)
  return <div className="mx-auto max-w-5xl space-y-5"><h1 className="local-display text-3xl">Sözleşme, iş artışı ve devir</h1>{identity ? !uuid(identity) ? <p role="alert">İnceleme bağlantısı geçersiz.</p> : <Loadable state={state} rows={4}>{data => isContractInput(data.contract_input) ? <Workspace key={identity} identity={identity} initial={data.contract_input} /> : <p role="alert">Bu kayıt sözleşme girdisi içermiyor.</p>}</Loadable> : <Workspace />}</div>
}
