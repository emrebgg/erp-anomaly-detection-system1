import { Link } from 'react-router-dom'
import { useEffect, useId, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { assessmentAvailability, DOMAINS, getReviewSession, GRADES, keepReviewSession, localReviewJSON, localReviewProgress,
  readLocalReviewPacket, SIGNALS, validateLocalReviewPacket, type Assessment, type LocalReviewPacket } from '@/lib/local-review-packet'
import { istanbulToday } from '@/lib/procurement-expert-review'
import LocalReviewAutomatic, { LocalReviewRecords, LocalReviewSources } from '@/components/local-review-content'

const field = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
type Session = NonNullable<ReturnType<typeof getReviewSession>>
const roleNames = { legal_basis_and_follow_up: 'Dayanak ve belge önceliği seçimi', follow_up_only: 'Yalnız belge isteme önceliği; mevzuat hükmü seçimi yok', presentation_only: 'Önceki sürümün sunum seçimi; bağımsız hukuk gerekçesi değil', none: 'Bu bölümde model seçimi yok' }

function AssessmentForm({ packet, targetId, value, update }: { packet: LocalReviewPacket; targetId: string; value: Assessment; update: (patch: Partial<Assessment>) => void }) {
  const id = useId(); const [search, setSearch] = useState(''), [page, setPage] = useState(1), [extra, setExtra] = useState(''), [reference, setReference] = useState('')
  const available = assessmentAvailability(packet, targetId)
  const matching = packet.evidence.records.filter(r => `${r.id} ${r.table} ${r.original_id}`.toLocaleLowerCase('tr-TR').includes(search.toLocaleLowerCase('tr-TR')))
  const pages = Math.max(1,Math.ceil(matching.length/10)), actualPage = Math.min(page,pages)
  const toggle = (ids: string[], key: string, on: boolean) => on ? [...ids,key] : ids.filter(v => v !== key)
  return <div className="space-y-5">
    <div className="grid gap-4 sm:grid-cols-2">{([['operational_signal','İşlemde anomali işareti'],['legal_relevance','Mevzuat ile olayın ilişkisi']] as const).map(([key,label]) => <label key={key} className="space-y-2 text-sm"><span>{label}</span><select aria-label={label} className={field} value={value[key] ?? ''} onChange={e => update({ [key]: e.target.value || null })}><option value="">Görüş girilmedi</option>{Object.entries(SIGNALS).map(([v,t]) => <option key={v} value={v}>{t}</option>)}</select></label>)}</div>
    <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Dayanak kayıtları seç · {value.record_ids.length}</summary><label className="mt-3 block space-y-2 text-sm"><span>Kayıtlarda ara</span><input className={field} value={search} onChange={e => { setSearch(e.target.value); setPage(1) }} /></label><div className="mt-3 space-y-2">{matching.slice((actualPage-1)*10,actualPage*10).map(r => <label key={r.id} className="flex items-start gap-2 rounded bg-muted/30 p-2 text-xs"><input type="checkbox" className="mt-1" aria-label={`Dayanak ${r.id}`} checked={value.record_ids.includes(r.id)} onChange={e => update({ record_ids: toggle(value.record_ids,r.id,e.target.checked) })} /><span className="min-w-0 break-all">{DOMAINS[r.domain]} · {r.table} · {r.original_id}<span className="mt-1 block text-muted-foreground">{r.id}</span></span></label>)}</div>{pages > 1 && <div className="mt-3 flex items-center gap-3"><Button size="sm" variant="outline" disabled={actualPage === 1} onClick={() => setPage(actualPage-1)}>Önceki kayıtlar</Button><span className="text-xs">{actualPage}/{pages}</span><Button size="sm" variant="outline" disabled={actualPage === pages} onClick={() => setPage(actualPage+1)}>Sonraki kayıtlar</Button></div>}</details>
    <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">İlişkilendirilen mevzuatı seç · {value.source_ids.length}</summary><div className="mt-3 space-y-2">{packet.evidence.reference_materials.map(s => <label key={s.id} className="flex items-start gap-2 rounded bg-muted/30 p-2 text-xs"><input type="checkbox" className="mt-1" aria-label={`Kaynak ${s.id}`} checked={value.source_ids.includes(s.id)} onChange={e => update({ source_ids: toggle(value.source_ids,s.id,e.target.checked) })} /><span className="break-words">{s.title}</span></label>)}</div></details>
    {available.explanation ? <label className="block space-y-2 text-sm"><span>Otomatik gerekçenin değerlendirmesi</span><select aria-label="Otomatik gerekçenin değerlendirmesi" className={field} value={value.grounded_explanation ?? ''} onChange={e => update({ grounded_explanation: e.target.value as Assessment['grounded_explanation'] || null })}><option value="">Görüş girilmedi</option>{Object.entries(GRADES).filter(([v]) => v !== 'not_available').map(([v,t]) => <option key={v} value={v}>{t}</option>)}</select></label> : <p className="rounded-lg bg-muted/30 p-3 text-xs leading-6 text-muted-foreground">Bu görünümde puanlanacak otomatik gerekçe yok. Kayıtlar için kendi işlem ve mevzuat görüşünüzü yazabilirsiniz.</p>}
    {available.draft && <label className="block space-y-2 text-sm"><span>Modelin yazdığı gerekçe taslağının değerlendirmesi</span><select aria-label="Modelin yazdığı gerekçe taslağının değerlendirmesi" className={field} value={value.model_draft ?? ''} onChange={e => update({ model_draft: e.target.value as Assessment['model_draft'] || null })}><option value="">Görüş girilmedi</option>{Object.entries(GRADES).filter(([v]) => v !== 'not_available').map(([v,t]) => <option key={v} value={v}>{t}</option>)}</select></label>}
    {available.model ? <div className="space-y-3"><p className="text-xs leading-6 text-muted-foreground">Bu bölümdeki gerçek model görevi: {available.roles.map(r => roleNames[r]).join(' · ')}</p><label className="block space-y-2 text-sm"><span>Modelin yaptığı seçimin değerlendirmesi</span><select aria-label="Modelin yaptığı seçimin değerlendirmesi" className={field} value={value.model_selection ?? ''} onChange={e => update({ model_selection: e.target.value as Assessment['model_selection'] || null })}><option value="">Görüş girilmedi</option>{Object.entries(GRADES).filter(([v]) => v !== 'not_available').map(([v,t]) => <option key={v} value={v}>{t}</option>)}</select></label></div> : <p className="rounded-lg bg-muted/30 p-3 text-xs leading-6 text-muted-foreground">Bu bölümde gerçek model seçimi yok. Şablon, geri dönüş veya gösterilmeyen çıktı model başarısı diye puanlanamaz.</p>}
    <div className="space-y-2"><label htmlFor={id} className="text-sm">Değerlendirme gerekçesi</label><textarea id={id} className={`${field} min-h-32`} maxLength={4000} value={value.notes ?? ''} onChange={e => update({ notes: e.target.value || null })} /></div>
    <label className="block space-y-2 text-sm"><span>Eksik belge veya bilgi</span><input className={field} maxLength={400} value={extra} onChange={e => setExtra(e.target.value)} /></label><Button size="sm" variant="outline" disabled={!extra.trim() || value.missing_information.length >= 20} onClick={() => { update({ missing_information: [...value.missing_information,extra.trim()] }); setExtra('') }}>Belge ihtiyacını ekle</Button>
    {value.missing_information.map((t,i) => <div key={i} className="flex justify-between gap-3 rounded border p-2 text-xs"><span className="break-words">{t}</span><button type="button" className="underline" aria-label={`Belge ihtiyacı ${i+1} kaldır`} onClick={() => update({ missing_information: value.missing_information.filter((_,n) => n !== i) })}>Kaldır</button></div>)}
    <label className="block space-y-2 text-sm"><span>Pakette bulunmayan mevzuat veya belge dayanağı</span><input className={field} maxLength={500} value={reference} onChange={e => setReference(e.target.value)} /></label><Button size="sm" variant="outline" disabled={!reference.trim() || value.external_references.length >= 20} onClick={() => { update({ external_references: [...value.external_references,reference.trim()] }); setReference('') }}>Başka kaynak dayanağı ekle</Button>
    {value.external_references.map((t,i) => <div key={i} className="flex justify-between gap-3 rounded border p-2 text-xs"><span className="break-words">{t}</span><button type="button" className="underline" aria-label={`Harici dayanak ${i+1} kaldır`} onClick={() => update({ external_references: value.external_references.filter((_,n) => n !== i) })}>Kaldır</button></div>)}
    {!!value.external_references.length && <p className="text-xs leading-6 text-muted-foreground">Bu dayanaklar incelemeci beyanıdır; uygulamanın doğrulanmış kaynak havuzuna eklenmez ve otomatik açılmaz.</p>}
  </div>
}

export function LocalReviewPage() {
  const [session, setSession] = useState<Session | undefined>(getReviewSession), [active, setActive] = useState('case'), [error, setError] = useState(''), [message, setMessage] = useState(''), [busy, setBusy] = useState(false)
  const request = useRef(0)
  useEffect(() => { window.scrollTo({ top: 0, left: 0, behavior: 'instant' }) }, [])
  useEffect(() => () => { request.current++ }, [])
  useEffect(() => {
    if (!session?.dirty) return
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload',warn); return () => window.removeEventListener('beforeunload',warn)
  }, [session?.dirty])
  function remember(value: Session) { setSession(value); keepReviewSession(value) }
  async function load(file: File) {
    const generation = ++request.current; setBusy(true); setError(''); setMessage('')
    try {
      const packet = await readLocalReviewPacket(file,session?.expectedCase)
      if (generation !== request.current) return
      if (session?.dirty && !window.confirm('Açık görüşlerin yerine dosyadaki görüşler alınacak. Saklamak için önce indirin. Devam edilsin mi?')) return
      remember({ packet, expectedCase: session?.expectedCase, dirty: false }); setActive('case')
      setMessage(session?.expectedCase ? 'Dosya özgün kayıtlı incelemeyle eşleşti.' : 'Dosya içi bütünlük denetlendi. Kaynak ve incelemeci kimliği doğrulanmadı.')
    } catch (e) { if (generation === request.current) setError(`${e instanceof Error ? e.message : 'Dosya açılamadı.'}${session ? ' Açık görüşleriniz korundu.' : ''}`) }
    finally { if (generation === request.current) setBusy(false) }
  }
  function update(patch: Partial<Assessment>) {
    if (!session) return
    const review = session.packet.review
    const changed = active === 'case' ? { ...review, case_assessment: { ...review.case_assessment,...patch } } : { ...review, findings: review.findings.map(f => f.target_id === active ? { ...f,...patch } : f) }
    remember({ ...session, packet: { ...session.packet, review: changed }, dirty: true }); setMessage('')
  }
  function reviewer(patch: Partial<LocalReviewPacket['review']['reviewer']>) {
    if (!session) return
    remember({ ...session, packet: { ...session.packet, review: { ...session.packet.review, reviewer: { ...session.packet.review.reviewer,...patch } } }, dirty: true }); setMessage('')
  }
  async function download() {
    if (!session) return
    const generation = ++request.current
    setBusy(true); setError('')
    try {
      const packet = await validateLocalReviewPacket(session.packet,session.expectedCase)
      if (generation !== request.current) return
      const url = URL.createObjectURL(new Blob([localReviewJSON(packet)], { type: 'application/json' })); const a = document.createElement('a'); a.href = url; a.download = `insan-gorusu-${packet.evidence.case_reference.saved_case_id}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url),1000)
      remember({ ...session, packet, dirty: false }); setMessage('Görüş dosyası indirildi. Sunucuda kayıt veya model çağrısı yapılmadı.')
    } catch (e) { if (generation === request.current) setError(e instanceof Error ? e.message : 'Dosya indirilemedi.') }
    finally { if (generation === request.current) setBusy(false) }
  }
  function independent() {
    if (!session) return
    if (session.dirty && !window.confirm('Yeni dosya açmadan önce mevcut görüşleri indirin. Bağlantı kaldırılsın mı?')) return
    // Retain the current packet and human notes, only detach matching to the saved case.
    remember({ ...session, expectedCase: undefined }); setMessage('Özgün kayıt eşleştirmesi kaldırıldı. Sonraki dosya yalnız kendi iç bütünlüğüyle açılacak.')
  }
  const packet = session?.packet, progress = packet ? localReviewProgress(packet) : undefined
  const assessment = packet ? active === 'case' ? packet.review.case_assessment : packet.review.findings.find(f => f.target_id === active) : undefined
  return <div className="mx-auto max-w-5xl space-y-6"><div><h1 className="local-display text-3xl">İnsan değerlendirmesi</h1><p className="mt-3 text-sm leading-7 text-muted-foreground">İşlem işaretini, mevzuat ilişkisini, otomatik gerekçeyi ve gerçek model seçimini ayrı değerlendirin. Girilen görüşler indirdiğiniz dosyada incelemeci beyanı olarak tutulur.</p></div>
    <Link to="/degerlendirme/karsilastir" className="inline-block text-sm underline underline-offset-4">İki görüşü karşılaştır</Link>
    <section className="space-y-3 rounded-xl border p-5"><label className="block space-y-2 text-sm font-medium"><span>Değerlendirme dosyası aç</span><input type="file" accept=".json" className={field} disabled={busy} onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; if (file) void load(file) }} /></label><p className="text-xs leading-6 text-muted-foreground">JSON · En fazla 8 MiB. Kaynak kayıtları bu bilgisayarda açılır; dosya açma veya görüş yazma model çağırmaz. Görüşleri indirmeden pencereyi kapatmayın.</p>{session?.expectedCase && <><p className="text-sm">Bu oturum yalnız seçilen özgün kayıtla eşleşen dosyayı kabul eder.</p><Button size="sm" variant="outline" onClick={independent} disabled={busy}>Başka dosya için özgün kayıt eşleştirmesini kaldır</Button></>}</section>
    {error && <p role="alert" className="rounded-lg border border-destructive/40 p-4 text-sm text-destructive">{error}</p>}{message && <p role="status" className="rounded-lg bg-muted/40 p-4 text-sm">{message}</p>}
    {packet && assessment && <fieldset disabled={busy} className="space-y-6">
      <section className="space-y-4 rounded-xl border p-5"><h2 className="font-semibold">{packet.model_outputs_hidden ? 'Yalnız kayıtlar ve kaynaklar · otomatik sonuç gizli' : 'Otomatik sonuç ve model kapsamı dahil'}</h2><p className="text-xs leading-6 text-muted-foreground">Kaynak uygulama sürümü: {packet.evidence.case_reference.source_app_version}. Dosya içeriği özeti imza veya kaynağın gerçekliğinin kanıtı değildir. Bu ekranda başka dosyalara veya otomatik sonuçlara erişmek bağımsız kör değerlendirme koşullarını etkileyebilir.</p><div className="grid gap-4 sm:grid-cols-3"><label className="space-y-2 text-sm"><span>İncelemeci adı</span><input className={field} maxLength={120} value={packet.review.reviewer.name ?? ''} onChange={e => reviewer({ name: e.target.value || null })} /></label><label className="space-y-2 text-sm"><span>Görev / uzmanlık</span><input className={field} maxLength={400} value={packet.review.reviewer.qualification ?? ''} onChange={e => reviewer({ qualification: e.target.value || null })} /></label><label className="space-y-2 text-sm"><span>Değerlendirme tarihi</span><input type="date" className={field} max={istanbulToday()} value={packet.review.reviewer.reviewed_on ?? ''} onChange={e => reviewer({ reviewed_on: e.target.value || null })} /></label></div><p className="text-xs leading-6 text-muted-foreground">Ad, görev ve tarih incelemeci beyanıdır. İkinci incelemeci uzlaşması veya kimlik doğrulaması yapılmaz.</p></section>
      <section className="space-y-5 rounded-xl border p-5"><label className="block space-y-2 text-sm font-medium"><span>Değerlendirilecek bölüm</span><select aria-label="Değerlendirilecek bölüm" className={field} value={active} onChange={e => setActive(e.target.value)}><option value="case">Dosyanın geneli · kaçırılan işaretler dahil</option>{packet.analysis?.targets.map(t => <option key={t.id} value={t.id}>{DOMAINS[t.domain]} · {t.title} · {t.original_id}</option>)}</select></label><AssessmentForm key={packet.integrity.protected_sha256+active} packet={packet} targetId={active} value={assessment} update={update} /></section>
      <details className="rounded-xl border p-5"><summary className="cursor-pointer text-sm font-medium">Özgün kayıtlar ve kurum kapsamı</summary><LocalReviewRecords packet={packet} /></details>
      <details className="rounded-xl border p-5"><summary className="cursor-pointer text-sm font-medium">Mevzuat kaynakları</summary><LocalReviewSources packet={packet} /></details>
      {packet.analysis && <details className="rounded-xl border p-5" data-testid="local-review-automatic-result"><summary className="cursor-pointer text-sm font-medium">Özgün otomatik sonuç, mevzuat gerekçesi ve model kapsamı</summary><p className="mt-3 text-xs leading-6 text-muted-foreground">Hesaplanan bütün alanlar ve modelin gerçek seçimleri özgün biçimiyle korunur. Yalnız modelin seçtiği dayanak, kesin aykırılık sonucu değildir.</p><LocalReviewAutomatic packet={packet} /></details>}
      <section className="space-y-3 rounded-xl border p-5"><p className="text-sm">{progress?.completed} / {progress?.total} bölümün gerekli form alanları dolu. Bu sayı doğruluk veya uzman onayı değildir.</p><Button disabled={busy} onClick={download}>Görüş dosyasını indir</Button><p className="text-xs leading-6 text-muted-foreground">Eksik görüşler taslak olarak indirilebilir. Dosyanın geneli, alarm üretilmeyen veya kaçırılmış olabilecek işaretler için de kullanılabilir. Kişi, seçim bağımsızlığı ve hukuki doğruluk doğrulanmış sayılmaz.</p></section>
    </fieldset>}
  </div>
}
