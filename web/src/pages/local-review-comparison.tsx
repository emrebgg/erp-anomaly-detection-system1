import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { DOMAINS, GRADES, SIGNALS, localReviewProgress, readLocalReviewPacket, type LocalReviewPacket } from '@/lib/local-review-packet'
import { COMPARISON_FIELDS, compareLocalReviews, comparisonJSON, type ComparedSection, type RatingField, type ReviewComparison } from '@/lib/local-review-comparison'

const field = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const labels: Record<string, string> = { ...SIGNALS, ...GRADES }
const states = { agree: 'Aynı puan', disagree: 'Farklı puan', unresolved: 'Eksik / belirsiz / değerlendirilmedi', not_applicable: 'Bu çıktı yok' }
const ratingFields = Object.keys(COMPARISON_FIELDS) as RatingField[]
type Loaded = { packet: LocalReviewPacket; name: string }
function Section({ value }: { value: ComparedSection }) {
  return <article className="min-w-0 space-y-3 rounded-lg border p-4" data-testid="comparison-section">
    <h3 className="break-words text-sm font-semibold">{value.title}</h3><p className="break-all text-xs text-muted-foreground">{value.id}</p>
    <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr><th className="p-2">Boyut</th><th className="p-2">İlk görüş</th><th className="p-2">İkinci görüş</th><th className="p-2">Karşılaştırma</th></tr></thead><tbody>{ratingFields.map(key => {
      const pair = value.ratings[key]
      return <tr key={key} className="border-t"><th className="p-2 font-medium">{COMPARISON_FIELDS[key]}</th><td className="p-2">{pair.left ? labels[pair.left] : 'Görüş girilmedi'}</td><td className="p-2">{pair.right ? labels[pair.right] : 'Görüş girilmedi'}</td><td className={`p-2 ${pair.state === 'disagree' ? 'font-semibold text-amber-800 dark:text-amber-300' : ''}`}>{states[pair.state]}</td></tr>
    })}</tbody></table></div>
    {(value.differing_record_ids || value.differing_source_ids || value.differing_external_references) && <p className="text-xs leading-6">Dayanak seçimleri farklı: {[value.differing_record_ids && 'kayıtlar', value.differing_source_ids && 'paketteki kaynaklar', value.differing_external_references && 'harici beyanlar'].filter(Boolean).join(', ')}. Bu fark tek başına görüş çelişkisi değildir.</p>}
    <details><summary className="cursor-pointer text-xs font-medium">İki görüşün gerekçesi ve dayanakları</summary><div className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2">{[value.left, value.right].map((a, i) => <div key={i} className="min-w-0 space-y-2 rounded-lg bg-muted/30 p-3 text-xs leading-6"><p className="font-semibold">{i === 0 ? 'İlk görüş' : 'İkinci görüş'}</p><p className="whitespace-pre-wrap break-words">{a.notes || 'Gerekçe girilmedi.'}</p><p className="break-all">Kayıtlar: {a.record_ids.join(', ') || 'Seçilmedi'}</p><p className="break-all">Kaynaklar: {a.source_ids.join(', ') || 'Seçilmedi'}</p><p className="break-words">Harici dayanak beyanları: {a.external_references.join(' · ') || 'Yok'}</p><p className="break-words">Eksik bilgi beyanları: {a.missing_information.join(' · ') || 'Yok'}</p></div>)}</div></details>
  </article>
}

export function LocalReviewComparisonPage() {
  const [loaded, setLoaded] = useState<(Loaded | undefined)[]>([undefined, undefined]), [report, setReport] = useState<ReviewComparison>(), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const [filter, setFilter] = useState('all'), [page, setPage] = useState(1), request = useRef(0)
  useEffect(() => () => { request.current++ }, [])
  async function load(file: File, side: number) {
    const current = ++request.current; setBusy(true); setError('')
    try {
      const packet = await readLocalReviewPacket(file)
      if (current !== request.current) return
      setLoaded(previous => previous.map((item, i) => i === side ? { packet, name: file.name } : item)); setReport(undefined); setFilter('all'); setPage(1)
    } catch (e) { if (current === request.current) setError(`${e instanceof Error ? e.message : 'Dosya açılamadı.'} Önceki geçerli dosyalar ve karşılaştırma korundu.`) }
    finally { if (current === request.current) setBusy(false) }
  }
  async function compare() {
    if (!loaded[0] || !loaded[1]) return
    const current = ++request.current; setBusy(true); setError('')
    try { const value = await compareLocalReviews(loaded[0].packet, loaded[1].packet); if (current === request.current) { setReport(value); setFilter('all'); setPage(1) } }
    catch (e) { if (current === request.current) setError(e instanceof Error ? e.message : 'Görüşler karşılaştırılamadı.') }
    finally { if (current === request.current) setBusy(false) }
  }
  function download() {
    if (!report) return
    try {
      const url = URL.createObjectURL(new Blob([comparisonJSON(report)], { type: 'application/json' })), a = document.createElement('a')
      a.href = url; a.download = `gorus-karsilastirma-${report.case_reference.saved_case_id}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (e) { setError(e instanceof Error ? e.message : 'Karşılaştırma indirilemedi.') }
  }
  const rows = useMemo(() => (report?.findings ?? []).filter(row => filter === 'all' || filter === 'disagree' && Object.values(row.ratings).some(p => p.state === 'disagree')
    || filter === 'unresolved' && Object.values(row.ratings).some(p => p.state === 'unresolved')
    || filter === 'evidence' && (row.differing_record_ids || row.differing_source_ids || row.differing_external_references)), [report, filter])
  const pages = Math.max(1, Math.ceil(rows.length / 10)), currentPage = Math.min(page, pages)
  return <div className="mx-auto max-w-5xl space-y-6">
    <Link className="text-sm underline underline-offset-4" to="/degerlendirme">İnsan değerlendirmesine dön</Link>
    <div><h1 className="local-display text-3xl">İki görüşü karşılaştır</h1><p className="mt-3 text-sm leading-7 text-muted-foreground">Aynı incelemenin aynı görünümünü ayrı ayrı değerlendiren iki kişinin indirdiği dosyaları açın. Görüşleri ayrı topladıktan sonra karşılaştırın. Mevcut değerlendirme taslağınız bu işlemle değiştirilmez.</p></div>
    <div className="grid gap-4 sm:grid-cols-2">{[0, 1].map(side => {
      const item = loaded[side], progress = item ? localReviewProgress(item.packet) : undefined
      return <section key={side} className="min-w-0 space-y-3 rounded-xl border p-5"><label className="block space-y-2 text-sm font-medium"><span>{side === 0 ? 'İlk incelemecinin dosyası' : 'İkinci incelemecinin dosyası'}</span><input type="file" accept=".json" disabled={busy} className={field} onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; if (file) void load(file, side) }} /></label>{item && <div className="space-y-1 break-words text-xs leading-6" data-testid={`comparison-input-${side}`}><p>{item.name}</p><p className="font-medium">{item.packet.review.reviewer.name || 'İncelemeci adı girilmedi'}</p><p>{item.packet.review.reviewer.qualification || 'Görev girilmedi'} · {item.packet.review.reviewer.reviewed_on || 'Tarih girilmedi'}</p><p>{item.packet.mode === 'records_only' ? 'Yalnız kayıtlar ve kaynaklar' : 'Otomatik sonuç dahil'} · {progress?.completed} / {progress?.total} bölümün form alanları dolu</p><p className="break-all">Kayıt: {item.packet.evidence.case_reference.saved_case_id}</p></div>}</section>
    })}</div>
    <p className="text-xs leading-6 text-muted-foreground">Her dosya en fazla 8 MiB. Dosyalar bu pencerede işlenir; sunucuya kaydedilmez ve model çağrılmaz. Ad, görev ve tarih beyanı kişi kimliğini veya bağımsızlığı doğrulamaz. Ayrılınca dosyaları yeniden seçmeniz gerekir.</p>
    <Button disabled={busy || !loaded[0] || !loaded[1]} onClick={compare}>{busy ? 'Dosyalar denetleniyor…' : 'Görüşleri karşılaştır'}</Button>
    {error && <p role="alert" className="rounded-lg border border-destructive/40 p-4 text-sm">{error}</p>}
    {report && <div className="space-y-5" data-testid="review-comparison"><section className="space-y-3 rounded-xl border p-5"><h2 className="font-semibold">İki görüş karşılaştırıldı</h2><p className="text-sm leading-7">{report.inputs.map(i => i.reviewer.name).join(' / ')} · {report.findings.length} bulgu. Uyum, doğruluk veya uzlaşma kararı değildir.</p><p className="text-xs leading-6 text-muted-foreground">Aşağıdaki sayılar yalnız bulgulara aittir; dosyanın geneli ayrıca gösterilir. Aynı sürecin işaretleri bağımsız vaka sayılmaz. Belirsiz, kapsam dışı, değerlendirilmedi ve boş puanlar uyum paydasına alınmaz. Form tamlığı yukarıda ayrıca gösterilir.</p>
      {report.findings.length ? <div className="overflow-x-auto"><table className="w-full text-left text-xs" data-testid="comparison-metrics"><thead><tr><th className="p-2">Boyut</th><th className="p-2">İki net puan</th><th className="p-2">Aynı</th><th className="p-2">Farklı</th><th className="p-2">Eksik / belirsiz</th><th className="p-2">Bu çıktı yok</th></tr></thead><tbody>{ratingFields.map(key => { const m = report.metrics[key]; return <tr key={key} className="border-t"><th className="p-2 font-medium">{COMPARISON_FIELDS[key]}</th><td className="p-2">{m.paired} / {m.eligible}</td><td className="p-2">{m.agree}</td><td className="p-2">{m.disagree}</td><td className="p-2">{m.unresolved}</td><td className="p-2">{m.not_applicable}</td></tr> })}</tbody></table></div> : <p className="text-sm">Yalnız kayıtlar paketinde otomatik bulgu listesi yok; bulgu uyumu hesaplanmadı.</p>}
      <Button variant="outline" onClick={download}>Karşılaştırmayı indir</Button><p className="text-xs leading-6 text-muted-foreground">İndirilen dosya iki görüşün puanlarını, gerekçelerini, atıflarını ve özgün dosyaların içerik özetlerini taşır. Otomatik uzlaşma veya hukuki karar üretilmez.</p></section>
      <section className="space-y-3"><h2 className="font-semibold">Dosyanın geneli · bulgu metriklerine dahil değil</h2><Section value={report.case_assessment} /></section>
      {!!report.findings.length && <section className="space-y-4"><label className="block space-y-2 text-sm"><span>Gösterilecek bulgular</span><select aria-label="Gösterilecek bulgular" className={field} value={filter} onChange={e => { setFilter(e.target.value); setPage(1) }}><option value="all">Tüm bulgular</option><option value="disagree">Farklı puanlar</option><option value="unresolved">Eksik veya belirsiz görüşler</option><option value="evidence">Dayanak seçimi farklı</option></select></label><p className="text-xs text-muted-foreground">{rows.length} bulgu · Sayfa {currentPage} / {pages}</p>{rows.slice((currentPage - 1) * 10, currentPage * 10).map(row => <div key={row.id} className="space-y-2"><p className="text-xs text-muted-foreground">{DOMAINS[row.domain as keyof typeof DOMAINS]}</p><Section value={row} /></div>)}{!rows.length && <p className="rounded-lg border border-dashed p-4 text-sm">Bu filtrede bulgu yok.</p>}{pages > 1 && <div className="flex gap-3"><Button variant="outline" disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)}>Önceki</Button><Button variant="outline" disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)}>Sonraki</Button></div>}</section>}
    </div>}
  </div>
}
