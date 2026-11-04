import { Scale } from 'lucide-react'
import { Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import type { LegalReference, ReviewResult, Source } from '@/lib/procurement-legal'

const ELIGIBILITY = { candidate: 'İlgili düzenleme adayı', unknown: 'Kurum kapsamı doğrulanmadı', out_of_scope: 'Bu işlem için kapsam dışında' }
const TEMPORAL = { verified: 'Belirtilen fıkra ve işlem tarihi doğrulandı', partial: 'Tarihlerin bir bölümü doğrulandı', unverified: 'Tarihsel sürüm doğrulanmadı', integrity_failed: 'Kaynak bütünlüğü doğrulanamadı' }

export function LegalReferenceView({ source, reference }: { source: Source; reference: LegalReference }) {
  const selected = new Set(reference.applicability.date_resolutions.flatMap(r => r.excerpt_ids))
  const excerpts = source.source_excerpts.filter(e => selected.has(e.id) && e.verified)
  const urls = [...new Set(reference.applicability.date_resolutions.flatMap(r => r.document_urls ?? []))]
  return <div className="space-y-2 border-t pt-4">
    <div className="flex flex-wrap items-center gap-2"><Scale className="size-4" aria-hidden /><h4 className="text-sm font-semibold">{source.law} · m. {source.article}</h4></div>
    <div className="flex flex-wrap gap-2"><Badge variant="secondary">{ELIGIBILITY[reference.applicability.eligibility]}</Badge><Badge variant="outline">{TEMPORAL[reference.applicability.temporal_status]}</Badge></div>
    <div className="rounded-md bg-muted/40 p-3"><p className="mb-1 text-xs font-semibold">Bu bulguyla ilişkisi</p><p className="text-sm leading-relaxed">{reference.connection}</p></div>
    <p className="text-xs leading-relaxed text-muted-foreground">Doğrulama kapsamı: {source.verification_scope}</p>
    {reference.applicability.eligibility === 'candidate' && <p className="text-sm leading-relaxed">{source.summary}</p>}
    <p className="text-sm text-muted-foreground">{source.mapping_limit}</p>
    <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">{reference.applicability.reasons.map(t => <li key={t}>{t}</li>)}</ul>
    <details className="text-xs"><summary className="cursor-pointer font-medium">Resmî kaynak, hüküm metni ve tarih eşlemesi</summary><div className="mt-3 space-y-3">
      <p className="text-muted-foreground">{source.edition}</p>
      <p className="text-muted-foreground">Dosya bütünlüğü: {source.source_integrity === 'verified' ? 'Doğrulandı' : 'Doğrulanamadı'}. İncelenen kaynak tarihi: {source.verified_through}. Bu tarih hükmün yürürlük başlangıcı değildir.</p>
      {reference.applicability.date_resolutions.map(r => <div key={r.date} className="rounded-md border p-3"><p className="font-medium">İşlem: {r.date} · {r.status === 'verified' ? 'Hüküm sürümü eşleşti' : r.status === 'beyond_verification_date' ? 'Kaynak doğrulama tarihinden sonraki işlem' : r.status === 'repealed' ? 'Kaldırılan hüküm' : 'Bu tarih için doğrulanmış sürüm yok'}</p>{r.status === 'verified' && <p className="mt-1 text-muted-foreground">Yürürlük başlangıcı: {r.effective_from}{r.effective_to ? ` · ${r.effective_to} tarihinden önceki işlemler` : ''}. Kontrol edilen son gün: {r.verified_through}.</p>}</div>)}
      {excerpts.map(e => <blockquote key={e.id} className="border-l-2 pl-3 text-sm leading-relaxed">{e.text}</blockquote>)}
      {(urls.length ? urls : [source.url]).map((url, i) => <a key={url} className="mr-4 inline-block underline underline-offset-4" href={url} target="_blank" rel="noreferrer">Resmî belgeyi aç{urls.length > 1 ? ` · ${i+1}` : ''}</a>)}
    </div></details>
  </div>
}

export function ProcurementSourceSummary({ result }: { result: ReviewResult }) {
  const verified = result.source_verification
  return <Section title="Mevzuat doğrulama kaydı" description={`${verified.verified_documents}/${verified.total_documents} resmî dosyanın bütünlüğü doğrulandı · kaynak kontrolü ${verified.checked_on}`}>
    <p className="text-sm leading-relaxed">Dosya bütünlüğü, hükmün işlem tarihindeki sürümü ve kurumun kapsamı ayrı değerlendirilir. Doğrulama yalnız belirtilen fıkralar içindir; somut işlemin hukuken doğrulandığı anlamına gelmez.</p>
    <details className="mt-3 text-sm"><summary className="cursor-pointer font-medium">Kaynakların kapsamını ve kalan eksikleri göster</summary><div className="mt-4 grid gap-3 md:grid-cols-2">{result.sources.map(s => <div key={s.id} className="space-y-2 rounded-lg border p-3"><p className="font-medium">{s.law} · {s.article}</p><Badge variant="outline">{s.effective_to && !s.effective_from ? 'Kaldırıldı · güncel dayanak olamaz' : s.temporal_validation ? 'Seçili fıkralar için tarih desteği var' : 'Metin/arşiv var · tarih zinciri eksik'}</Badge><p className="text-xs leading-relaxed text-muted-foreground">{s.verification_scope}</p><a className="text-xs underline underline-offset-4" href={s.url} target="_blank" rel="noreferrer">Resmî kaynağı aç</a></div>)}</div></details>
    <details className="mt-3 text-xs"><summary className="cursor-pointer font-medium">Belge bütünlüğünün denetim izi</summary><p className="mt-2 break-all font-mono">Kaynak paketi SHA-256: {verified.registry_sha256}</p><div className="mt-2 space-y-2">{verified.documents.map(d => <p key={d.id} className="break-all text-muted-foreground">{d.id} · {d.verified ? 'doğrulandı' : 'doğrulanamadı'} · {d.sha256}</p>)}</div></details>
  </Section>
}

export function ProcurementThresholds({ result }: { result: ReviewResult }) {
  return <Section title="İşlem tarihine göre 22/d limit karşılaştırması" description="KDV hariç tutar, parasal limit kolu, yararlanıcı idare konumu ve özel limit incelemesi açıkça bildirilmelidir.">
    <div className="space-y-3">{result.threshold_checks.map(t => <div key={t.order_id} className="rounded-lg border p-3 text-sm"><p className="font-medium">{t.order_id} · {t.date}</p>{t.status === 'compared' && t.limit ? <><p className="mt-2">Bildirilen tutar: <strong className="font-mono">{t.amount} TRY</strong> · Standart limit: <strong className="font-mono">{t.limit.amount} TRY</strong></p><p className="mt-1 text-xs text-muted-foreground">Dönem: {t.limit.effective_from} — {t.limit.effective_to} tarihinden önce · {t.above_limit ? 'Limit aşımı inceleme adayı' : 'Bu limit için aşım işareti yok'}. Bildirilen kurum ve tutar belgeleri ayrıca doğrulanmalı.</p></> : <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{t.status === 'not_applicable' ? 'Alım yöntemi, kayıt durumu veya beyan edilen kapsam nedeniyle standart 22/d limiti uygulanmadı. ' : 'Karşılaştırma yapılamadı. '}{t.missing_information.join('; ')}</p>}</div>)}</div>
  </Section>
}
