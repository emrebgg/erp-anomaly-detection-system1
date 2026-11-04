import { Download, FileUp, LoaderCircle, Plus, X } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ChangeEvent } from 'react'
import { Button } from '@/components/ui/button'
import { makeExpertPacket, expertPacketJSON, SIGNAL_RATINGS, REASONING_RATINGS, type ExpertPacket, type HumanAssessment, type HumanReview } from '@/lib/procurement-expert-packet'
import { readExpertPacket, matchExpertPacket, reviewProgress, istanbulToday } from '@/lib/procurement-expert-review'
import { RECORD_TABLES } from '@/lib/procurement-records'
import type { ReviewResult } from '@/lib/procurement-legal'

const fieldClass = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-60'

function AssessmentForm({ packet, assessment, onChange }: { packet: ExpertPacket; assessment: HumanAssessment; onChange: (patch: Partial<HumanAssessment>) => void }) {
  const notesId = useId()
  const [recordQuery, setRecordQuery] = useState(''), [recordPage, setRecordPage] = useState(1), [additional, setAdditional] = useState('')
  const records = packet.evidence.records.filter(r => `${r.evidence_id} ${RECORD_TABLES[r.table] ?? r.table} ${r.record_id}`.toLocaleLowerCase('tr-TR').includes(recordQuery.toLocaleLowerCase('tr-TR')))
  const pages = Math.max(1, Math.ceil(records.length/10)), page = Math.min(recordPage, pages)
  const toggle = (ids: string[], id: string, checked: boolean) => checked ? [...ids, id] : ids.filter(v => v !== id)
  const hasLLM = packet.mode === 'reasoning_review' && packet.analysis?.explanation.mode === 'llm_draft'
  return <div className="space-y-4">
    <label className="block space-y-2 text-sm font-medium">İncelenen konu<input className={fieldClass} maxLength={200} value={assessment.topic ?? ''} onChange={e => onChange({ topic: e.target.value || null })} placeholder="İncelediğiniz işareti kendi sözlerinizle belirtin" /></label>
    <div className="grid gap-4 sm:grid-cols-2">{([['operational_signal', 'İşlem / anomali işareti'], ['legal_relevance', 'Mevzuat ile olay arasındaki ilişki']] as const).map(([key, title]) => <label key={key} className="block space-y-2 text-sm font-medium">{title}<select className={fieldClass} aria-label={title} value={assessment[key] ?? ''} onChange={e => onChange({ [key]: e.target.value || null })}><option value="">Henüz değerlendirilmedi</option>{Object.entries(SIGNAL_RATINGS).map(([value, name]) => <option key={value} value={value}>{name}</option>)}</select></label>)}</div>
    <p className="text-xs leading-relaxed text-muted-foreground">İşlem işaretini ve düzenlemenin olayla ilişkisini ayrı değerlendirin. Desteklenen bir ilişki, tek başına kesin ihlal kararı değildir.</p>
    <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Dayanak kayıtlarını seç · {assessment.record_ids.length}</summary><div className="mt-3 space-y-3">
      <label className="block space-y-2 text-xs">Kayıt kimliğinde veya tablo adında ara<input className={fieldClass} value={recordQuery} onChange={e => { setRecordQuery(e.target.value); setRecordPage(1) }} /></label>
      <div className="space-y-2">{records.slice((page-1)*10, page*10).map(r => <label key={r.evidence_id} className="flex min-w-0 items-start gap-2 rounded-md bg-muted/20 p-2 text-xs"><input className="mt-0.5" type="checkbox" aria-label={`Dayanak ${r.evidence_id}`} checked={assessment.record_ids.includes(r.evidence_id)} onChange={e => onChange({ record_ids: toggle(assessment.record_ids, r.evidence_id, e.target.checked) })} /><span className="break-all">{r.evidence_id} · {RECORD_TABLES[r.table] ?? r.table} · {r.record_id}</span></label>)}{!records.length && <p className="text-xs text-muted-foreground">Bu aramayla kayıt bulunamadı.</p>}</div>
      {pages > 1 && <div className="flex flex-wrap items-center gap-3"><Button type="button" size="sm" variant="outline" disabled={page <= 1} onClick={() => setRecordPage(page-1)}>Önceki kayıtlar</Button><span className="text-xs">{page}/{pages}</span><Button type="button" size="sm" variant="outline" disabled={page >= pages} onClick={() => setRecordPage(page+1)}>Sonraki kayıtlar</Button></div>}
      {!!assessment.record_ids.length && <div className="flex flex-wrap gap-2">{assessment.record_ids.map(id => <button key={id} type="button" className="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs" aria-label={`${id} dayanağını kaldır`} onClick={() => onChange({ record_ids: assessment.record_ids.filter(v => v !== id) })}>{id}<X className="size-3" /></button>)}</div>}
    </div></details>
    <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">İlişkilendirilen mevzuatı seç · {assessment.cited_source_ids.length}</summary><div className="mt-3 space-y-2">{packet.evidence.reference_materials.map(s => <label key={s.id} className="flex items-start gap-2 rounded-md bg-muted/20 p-2 text-xs"><input className="mt-0.5" type="checkbox" aria-label={`Mevzuat ${s.id}`} checked={assessment.cited_source_ids.includes(s.id)} onChange={e => onChange({ cited_source_ids: toggle(assessment.cited_source_ids, s.id, e.target.checked) })} /><span>{s.law} · {s.article}<span className="mt-1 block text-muted-foreground">{s.id}</span></span></label>)}</div></details>
    {hasLLM ? <label className="block space-y-2 text-sm font-medium">LLM gerekçesinin doğruluğu<select className={fieldClass} aria-label="LLM gerekçesinin doğruluğu" value={assessment.llm_reasoning ?? ''} onChange={e => onChange({ llm_reasoning: e.target.value as HumanAssessment['llm_reasoning'] || null })}><option value="">Henüz değerlendirilmedi</option>{Object.entries(REASONING_RATINGS).filter(([value]) => value !== 'not_available').map(([value, name]) => <option key={value} value={value}>{name}</option>)}</select></label> : <p className="rounded-md bg-muted/30 p-3 text-xs text-muted-foreground">Bu pakette LLM taslağı yok. Hesaplanan gözlem, LLM gerekçesi olarak puanlanmaz.</p>}
    <div className="space-y-2"><label htmlFor={notesId} className="block text-sm font-medium">Değerlendirme gerekçesi</label><textarea id={notesId} className={`${fieldClass} min-h-28`} maxLength={4000} value={assessment.notes ?? ''} onChange={e => onChange({ notes: e.target.value || null })} placeholder="Görüşünüzün hangi kayıtlara dayandığını, belirsizlikleri ve alternatif açıklamaları yazın." /></div>
    <div className="space-y-2"><label className="block space-y-2 text-sm font-medium">Ek belge veya bilgi ihtiyacı<input className={fieldClass} maxLength={400} value={additional} onChange={e => setAdditional(e.target.value)} /></label><Button type="button" variant="outline" size="sm" disabled={!additional.trim() || assessment.additional_evidence.length >= 20} onClick={() => { onChange({ additional_evidence: [...assessment.additional_evidence, additional.trim()] }); setAdditional('') }}><Plus />Belge ihtiyacını ekle</Button>{assessment.additional_evidence.map((text, i) => <div key={`${i}:${text}`} className="flex items-start justify-between gap-3 rounded-md border p-2 text-xs"><p className="min-w-0 break-words">{text}</p><button type="button" aria-label={`Ek belge ${i+1} kaldır`} className="shrink-0 rounded p-1 hover:bg-muted" onClick={() => onChange({ additional_evidence: assessment.additional_evidence.filter((_, index) => index !== i) })}><X className="size-3" /></button></div>)}</div>
  </div>
}

export default function ProcurementExpertReview({ result }: { result: ReviewResult }) {
  const [packet, setPacket] = useState<ExpertPacket>(), [section, setSection] = useState('case')
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [origin, setOrigin] = useState('')
  const input = useRef<HTMLInputElement | null>(null), generation = useRef(0)
  useEffect(() => () => { generation.current++ }, [])
  async function begin() {
    const current = ++generation.current; setBusy(true); setError('')
    try {
      const fresh = await makeExpertPacket(result, 'reasoning_review')
      if (current === generation.current) { setPacket(fresh); setSection('case'); setRevision(v => v+1); setOrigin('Bu inceleme için boş insan değerlendirmesi') }
    } catch (e) { if (current === generation.current) setError(e instanceof Error ? e.message : 'Değerlendirme açılamadı.') }
    finally { if (current === generation.current) setBusy(false) }
  }
  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]; event.target.value = ''; if (!file) return
    const current = ++generation.current; setBusy(true); setError(''); const hadDraft = !!packet
    try {
      const matched = await readExpertPacket(file, result)
      if (current === generation.current) { setPacket(matched); setSection('case'); setRevision(v => v+1); setOrigin(`Yüklenen dosya: ${file.name}`) }
    } catch (e) { if (current === generation.current) setError(`${e instanceof Error ? e.message : 'Değerlendirme yüklenemedi.'}${hadDraft ? ' Açık taslağınız korundu.' : ''}`) }
    finally { if (current === generation.current) setBusy(false) }
  }
  function update(fn: (review: HumanReview) => HumanReview) { setPacket(value => value ? { ...value, review: fn(value.review) } : value) }
  function updateAssessment(patch: Partial<HumanAssessment>) {
    update(review => section === 'case' ? { ...review, case_assessment: { ...review.case_assessment, ...patch } }
      : { ...review, findings: review.findings.map(f => f.finding_id === section ? { ...f, ...patch } : f) })
  }
  async function download() {
    if (!packet) return
    const current = ++generation.current; setBusy(true); setError('')
    try {
      const checked = await matchExpertPacket(packet, result)
      if (current !== generation.current) return
      const url = URL.createObjectURL(new Blob([expertPacketJSON(checked)], { type: 'application/json' }))
      const a = document.createElement('a'); a.href = url; a.download = `insan-degerlendirmesi-${checked.mode}-${result.case_sha256.slice(0, 12)}.json`; a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (e) { if (current === generation.current) setError(e instanceof Error ? e.message : 'Değerlendirme indirilemedi.') }
    finally { if (current === generation.current) setBusy(false) }
  }
  const progress = packet ? reviewProgress(packet) : undefined
  const assessment = packet && (section === 'case' ? packet.review.case_assessment : packet.review.findings.find(f => f.finding_id === section))
  const automaticFinding = section === 'case' ? undefined : result.findings.find(f => f.id === section)
  const missing = progress?.sections.find(s => s.id === section)?.missing ?? []
  return <div className="space-y-4" data-testid="expert-review-workspace">
    <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">İnsan görüşünü ayrı kaydedin veya doldurulan paketi bu incelemeyle karşılaştırın. Dosya tarayıcıda işlenir; sunucuya gönderilmez, kalıcı kaydedilmez ve modele aktarılmaz. İndirmeden sayfadan ayrılırsanız değişiklikler kaybolur.</p>
    <div className="flex flex-wrap gap-2"><Button type="button" variant="outline" onClick={begin} disabled={busy}>{busy ? <LoaderCircle className="animate-spin" /> : <Plus />}{packet ? 'Yeni boş değerlendirme' : 'İnsan değerlendirmesine başla'}</Button><Button type="button" variant="outline" onClick={() => input.current?.click()} disabled={busy}><FileUp />Doldurulan paketi yükle</Button><input ref={input} className="sr-only" type="file" accept=".json,application/json" aria-label="Doldurulan uzman paketi" onChange={upload} /></div>
    {packet && <p className="text-xs text-muted-foreground">Yeni değerlendirme veya dosya açmak ekrandaki taslağı değiştirir. Önce indirerek saklayın.</p>}
    {error && <p role="alert" className="rounded-lg border border-destructive/30 p-3 text-sm text-destructive">{error}</p>}
    <div role="status" aria-live="polite" className={busy ? 'text-sm text-muted-foreground' : 'sr-only'}>{busy ? 'Paketin kaynakları, analiz sürümü ve değerlendirme alanları kontrol ediliyor…' : ''}</div>
    {packet && progress && assessment && <div className="space-y-5 rounded-xl border border-sky-200 bg-sky-50/15 p-4 sm:p-5 dark:border-sky-900 dark:bg-sky-950/10" data-testid="human-review-form">
      <div className="space-y-2"><h3 className="text-sm font-semibold">İnsan görüşü · kimlik ve uzmanlık doğrulanmadı</h3><p className="break-words text-xs text-muted-foreground">{origin}</p><p className="text-xs leading-relaxed text-muted-foreground">Dosya bu vaka, kaynak ve açıklamayla eşleşiyor. Bu kontrol dosyanın kim tarafından hazırlandığını kanıtlamaz. Bu sayfada otomatik sonuçlar da görülebilir; model çıktısını gizleyen paket yüklemek burada bağımsız kör inceleme sağlamaz.</p></div>
      <fieldset disabled={busy} className="min-w-0 space-y-5 disabled:opacity-70"><legend className="sr-only">İnsan değerlendirmesi</legend>
        <div className="grid gap-3 sm:grid-cols-3"><label className="block min-w-0 space-y-2 text-sm font-medium">Değerlendiren kişi<input className={fieldClass} maxLength={120} value={packet.review.reviewer.name ?? ''} onChange={e => update(r => ({ ...r, reviewer: { ...r.reviewer, name: e.target.value || null } }))} /></label><label className="block min-w-0 space-y-2 text-sm font-medium">Uzmanlık / görev<input className={fieldClass} maxLength={400} value={packet.review.reviewer.qualification ?? ''} onChange={e => update(r => ({ ...r, reviewer: { ...r.reviewer, qualification: e.target.value || null } }))} /></label><label className="block min-w-0 space-y-2 text-sm font-medium">Değerlendirme tarihi<input className={fieldClass} type="date" max={istanbulToday()} value={packet.review.reviewer.reviewed_on ?? ''} onChange={e => update(r => ({ ...r, reviewer: { ...r.reviewer, reviewed_on: e.target.value || null } }))} /></label></div>
        <div className="border-t pt-4"><p className="text-sm font-medium" data-testid="human-review-progress">{progress.completed}/{progress.total} bölümün gerekli alanları tamam · {progress.identityComplete ? 'kişi bilgileri dolu' : 'kişi bilgileri eksik'}</p><p className="mt-1 text-xs text-muted-foreground">{progress.complete ? 'Form alanları tamam. Bu durum uzman doğrulaması veya hukuki başarı puanı değildir.' : 'Taslak olarak indirilebilir; tamamlanmamış alanlar değerlendirme sonucu sayılmaz.'}</p></div>
        <label className="block space-y-2 text-sm font-medium">Değerlendirilen bölüm<select className={fieldClass} aria-label="Değerlendirilen bölüm" value={section} onChange={e => setSection(e.target.value)}><option value="case">Vakanın geneli</option>{packet.review.findings.map(f => <option key={f.finding_id} value={f.finding_id}>{f.finding_id} · {result.findings.find(v => v.id === f.finding_id)?.title}</option>)}</select></label>
        {automaticFinding && <div className="rounded-lg border bg-background p-3 text-xs leading-relaxed"><p className="font-medium">Değerlendirilen otomatik gözlem</p><p className="mt-1 text-muted-foreground">{automaticFinding.observation}</p>{packet.analysis?.explanation.mode === 'llm_draft' && <p className="mt-2 text-muted-foreground">LLM taslağı: {packet.analysis.explanation.claims.find(c => c.finding_id === section)?.statement}</p>}</div>}
        <AssessmentForm key={`${revision}:${section}`} packet={packet} assessment={assessment} onChange={updateAssessment} />
        {!!missing.length && <p className="text-xs leading-relaxed text-muted-foreground" data-testid="human-review-missing">Bu bölümde eksik: {missing.join(', ')}.</p>}
      </fieldset>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4"><p className="max-w-2xl text-xs leading-relaxed text-muted-foreground">Bu görüş model kararını, mevzuat kaynaklarını veya başarı ölçümlerini değiştirmez. Kaynak kayıtları ve insan notları indirilen dosyada bulunur.</p><Button type="button" variant="outline" onClick={download} disabled={busy}><Download />Değerlendirmeli paketi indir</Button></div>
    </div>}
  </div>
}
