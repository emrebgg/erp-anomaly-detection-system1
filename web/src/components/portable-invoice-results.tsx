import { useState } from 'react'

import { Loadable, Section } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useApi } from '@/hooks/use-api'
import { formatNumber, formatPercent } from '@/lib/format'
import { invoiceFeatureLabels } from '@/lib/invoice-feature-labels'

type Metric = { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number; tn: number }
type Cohort = { kind: string; seed: number; model_sha256: string; threshold: number; cases: number; scored_cases: number; abstained_cases: number; positive_abstentions: number; all_positive_case_detection: number; scored_metrics: Metric }
type Report = { version: string; schema_version: string; model_sha256: string; threshold: number; fit_count: number; source_training_rows: number; target_training_rows: number; target_calibration_rows: number; features: string[]; cohorts: Cohort[]; success: boolean }
type Row = { case_id: string; primary_entity_id: string; primary_entity_type: string; score: number | null; alarm: boolean | null; abstention: string | null; y: number; type: string; outcome: string }
type Cases = { version: string; model_sha256: string; threshold: number; cohort: string; filter: string; page: number; limit: number; total: number; rows: Row[] }
type Reason = { version: string; cohort: string; case_id: string; model_sha256: string; threshold: number; status: string; abstention: string | null; score?: number; additivity_error?: number; facts?: { amount: string; currency: string; observed_at: string }; features?: { feature: string; input_value: number; contribution: number }[] }
const VERSION = 'portable_invoice_transfer_v1'
const pct = (n: number | null) => n === null ? 'Tanımsız' : formatPercent(n, 2)
const extra: Record<string, string> = {
  recent7_count: 'Son 7 günde aynı alıcı–satıcıdaki faturalar', near7_count: 'Son 7 günde tutarı en çok %1 farklı faturalar',
  closest7_gap: 'Son 7 gündeki en yakın tutarın göreli farkı', closest7_age_days: 'Son 7 gündeki en yakın tutara uzaklık, gün', closest7_known: 'Son 7 günde karşılaştırılabilir geçmiş var',
  closest7_terms_match: 'Son 7 gündeki en yakın faturayla vade aynı', closest7_terms_known: 'Bu yakın fatura için iki vade de biliniyor',
  closest30_gap: 'Son 30 gündeki en yakın tutarın göreli farkı', closest30_age_days: 'Son 30 gündeki en yakın tutara uzaklık, gün', closest30_known: 'Son 30 günde karşılaştırılabilir geçmiş var',
  cadence90_days: 'Son 90 gündeki tipik fatura aralığı, gün', last_terms_match: 'Son faturayla vade aynı', last_terms_known: 'Son fatura için iki vade de biliniyor',
}
const featureName = (name: string) => extra[name] || invoiceFeatureLabels[name] || name
const labels = ['Mükerrer fatura', 'Sipariş–fatura tutar farkı', 'Miktar farkı', 'Yanlış satıcı bağlantısı', 'Geçerli faturası olmayan ödeme', 'İki kez ödenen fatura', 'Kısmi ödeme / bakiye', 'Onay akışı hatası', 'Muhasebe tutar farkı', 'Muhasebe dönem hatası', 'Satıcı hesabı değişimi', 'Bankada görünmeyen ödeme', 'ERP’de görünmeyen banka kaydı', 'Banka–ERP tutar farkı', 'Yanlış ödeme eşleşmesi']
const typeName = (value: string) => !value || value === 'NO_FAILURE' ? 'Normal / geçerli istisna' : value.startsWith('F') ? labels[Number(value.slice(1, 3)) - 1] || value : value
const sourceName = (kind: string) => kind === 'finrca' ? 'FinRCA · farklı üretici' : 'SynB2B · kaynak içi'

function Explanation({ cohort, identity, model, threshold, onClose }: { cohort: string; identity: string; model: string; threshold: number; onClose: () => void }) {
  const request = useApi<Reason>(`/api/research/portable-invoices/explanation/${cohort}/${encodeURIComponent(identity)}`)
  const bad = request.data && (request.data.version !== VERSION || request.data.cohort !== cohort || request.data.case_id !== identity || request.data.model_sha256 !== model || request.data.threshold !== threshold)
  return <Dialog open onOpenChange={open => { if (!open) onClose() }}><DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
    <DialogHeader><DialogTitle>Ortak model bu kayıtta ne gördü?</DialogTitle><DialogDescription>{identity} · {cohort} · bütün kaynaklarla aynı model dosyası. LLM kullanılmaz.</DialogDescription></DialogHeader>
    <Loadable state={{ ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Açıklama sabit model kimliği veya seçilen vakayla uyuşmuyor.') : request.error }}>{data => data.status === 'abstained'
      ? <p className="rounded-lg border p-4 text-sm">Bu model bu vakaya karar vermedi. {data.abstention === 'no_invoice_primary_event' ? 'Başlangıç kaydı bir fatura değil; bu dar modelde gerekli fatura girdileri yok.' : 'Geçerli, pozitif bir fatura kaydı oluşturulamadı.'} Bu sonuç normal işlem sayılmadı; kapsam dışı olarak raporlandı.</p>
      : <div className="space-y-4 text-sm">
        <p>Tutar {data.facts?.amount}, birim {data.facts?.currency === 'NOMINAL' ? 'yayıncıda belirtilmemiş nominal birim' : data.facts?.currency}. Model skoru {formatNumber(data.score ?? 0)}, aynı sabit eşik {threshold.toFixed(6)}.</p>
        <div className="grid gap-3 sm:grid-cols-2">{[true, false].map(positive => <section className="rounded-lg border p-3" key={String(positive)}><h3 className="mb-3 font-medium">{positive ? 'Riski artıran geçmiş göstergeleri' : 'Riski azaltan geçmiş göstergeleri'}</h3><ul className="space-y-2">{data.features?.filter(f => positive ? f.contribution > 0 : f.contribution < 0).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 5).map(f => <li className="break-words" key={f.feature}>{featureName(f.feature)}: {formatNumber(f.input_value)} ({f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(4)})</li>)}</ul></section>)}</div>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer">41 girdi ve hesabın doğrulanması</summary><p className="mt-3">Katkılar + başlangıç değeri = modelin ham skoru. Yeniden kurma hatası {data.additivity_error?.toExponential(2)}. Etiket ve vaka türü bu girdiler arasında bulunmaz.</p><ul className="mt-3 space-y-2">{data.features?.map(f => <li className="break-words" key={f.feature}>{featureName(f.feature)}: {formatNumber(f.input_value)} / {f.contribution.toFixed(6)}</li>)}</ul></details>
        <p className="text-xs text-muted-foreground">Karar fatura geçmişiyle sınırlı. Sipariş, mal kabul, onay, muhasebe veya banka karşılaştırması yapılmaz. Skor kalibre edilmiş hile olasılığı, katkılar nedensellik veya mevzuat kanıtı değildir.</p>
      </div>}</Loadable>
  </DialogContent></Dialog>
}

function Queue({ cohort, model, threshold }: { cohort: string; model: string; threshold: number }) {
  const [outcome, setOutcome] = useState('all')
  const [page, setPage] = useState(1)
  const [identity, setIdentity] = useState<string | null>(null)
  const request = useApi<Cases>(`/api/research/portable-invoices/cases?cohort=${cohort}&outcome=${outcome}&page=${page}&limit=10`)
  const bad = request.data && (request.data.version !== VERSION || request.data.model_sha256 !== model || request.data.threshold !== threshold || request.data.cohort !== cohort || request.data.filter !== outcome || request.data.page !== page)
  return <div className="space-y-3">
    <div className="flex flex-wrap gap-2" aria-label="Ortak model vaka filtresi">{Object.entries({ all: 'Tümü', flagged: 'Alarmlar', fp: 'Yanlış alarmlar', fn: 'Kaçırılanlar', abstained: 'Karar verilmeyenler' }).map(([key, label]) => <Button key={key} variant={outcome === key ? 'default' : 'outline'} aria-pressed={outcome === key} onClick={() => { setOutcome(key); setPage(1); setIdentity(null) }}>{label}</Button>)}</div>
    <Loadable state={{ ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Kuyruk seçilen kaynak veya sabit modelle uyuşmuyor.') : request.error }}>{data => <>
      <p className="text-sm">{data.total.toLocaleString('tr-TR')} vaka. Etiket yalnız değerlendirme için gösterilir; model girdisi değildir.</p>
      <div className="overflow-x-auto"><table aria-label="Ortak model vaka kuyruğu" className="w-full min-w-[34rem] text-left text-sm"><thead><tr>{['Vaka', 'Veri etiketi', 'Sabit model kararı', 'İncele'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{data.rows.map(row => <tr key={row.case_id}><th scope="row" className="p-2 font-medium">{row.case_id}</th><td className="p-2">{typeName(row.type)}</td><td className="p-2">{row.alarm === null ? 'Kapsam dışı / karar yok' : row.alarm ? 'Risk işareti' : 'Alarm yok'}</td><td className="p-2"><Button variant="outline" size="sm" aria-label={`${row.case_id} ortak model açıklaması`} onClick={() => setIdentity(row.case_id)}>İncele</Button></td></tr>)}</tbody></table></div>
      {data.total === 0 && <p className="text-sm">Bu filtrede vaka yok.</p>}
      <div className="flex items-center gap-3"><Button variant="outline" disabled={page === 1} onClick={() => setPage(p => p - 1)}>Önceki</Button><span className="text-sm">Sayfa {page} / {Math.max(1, Math.ceil(data.total / data.limit))}</span><Button variant="outline" disabled={page * data.limit >= data.total} onClick={() => setPage(p => p + 1)}>Sonraki</Button></div>
    </>}</Loadable>
    {identity && <Explanation cohort={cohort} identity={identity} model={model} threshold={threshold} onClose={() => setIdentity(null)} />}
  </div>
}

export function PortableInvoiceResults() {
  const request = useApi<Report>('/api/research/portable-invoices')
  const [cohort, setCohort] = useState('finrca_2026102051')
  const bad = request.data && (request.data.version !== VERSION || request.data.fit_count !== 1 || request.data.target_training_rows !== 0 || request.data.target_calibration_rows !== 0 || request.data.features?.length !== 41 || !Array.isArray(request.data.cohorts) || request.data.cohorts.length !== 6 || request.data.cohorts.some(c => c.model_sha256 !== request.data!.model_sha256 || c.threshold !== request.data!.threshold))
  return <Section title="Tek model · farklı kaynaklarda yeniden eğitmeden test" description="Ortak fatura şeması; bir kez eğitim, aynı model dosyası ve aynı karar eşiği. Henüz üretim modelinin yerine geçmeyen araştırma adayı.">
    <Loadable state={{ ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Tek model deneyi beklenen model kimliği veya veri rolleriyle uyuşmuyor.') : request.error }}>{data => <div className="space-y-4">
      <p className="text-sm">Eğitim: yalnız 360.000 SynB2B kaydı. FinRCA eğitim ve eşik ayarına katılmadı. Para birimi bazında ayrı geçmiş, aynı 41 gösterge. Banka hesabı, sektör veya ülke bilgisi uydurulmadı. Altı yeni ağ/dünya, model sabitlendikten sonra oluşturuldu.</p>
      <p className="break-all rounded-lg border p-3 text-sm"><strong>Bütün satırlarda aynı model:</strong> {data.model_sha256}<br />Sabit eşik: {data.threshold.toFixed(6)} · hedefte yeniden eğitim: 0.</p>
      <div className="overflow-x-auto"><table aria-label="Tek model kaynak karşılaştırması" className="w-full min-w-[46rem] text-left text-sm"><caption className="mb-2 text-left">Bütün kaynaklar sentetik. Karar verilmeyen vakalar ayrıca sayılır; normal kabul edilmez.</caption><thead><tr>{['Kaynak / yeni ağ', 'Skorlanan / toplam', 'Precision', 'Recall', 'Tüm pozitiflerde tespit', 'Karar yok'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{data.cohorts.map(c => <tr key={c.kind + c.seed}><th scope="row" className="p-2 font-medium">{sourceName(c.kind)}<span className="block text-xs text-muted-foreground">{c.seed}</span></th><td className="p-2">{c.scored_cases.toLocaleString('tr-TR')} / {c.cases.toLocaleString('tr-TR')}</td><td className="p-2">{pct(c.scored_metrics.precision)}</td><td className="p-2">{pct(c.scored_metrics.recall)}</td><td className="p-2">{pct(c.all_positive_case_detection)}</td><td className="p-2">{c.abstained_cases}</td></tr>)}</tbody></table></div>
      <p className="rounded-lg border p-3 text-sm">Kaynaklar arası başarı koşulu {data.success ? 'sağlandı' : 'sağlanmadı'}. Precision/recall yalnız skorlanan vakaları ölçer. “Tüm pozitiflerde tespit”, karar verilmeyen pozitifleri de paydaya katar. Bu sonuç yeni şirket başarısını veya bütün ERP hata türlerinin tanınmasını kanıtlamaz.</p>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Ortak veri şeması ve sınırlar</summary><p className="mt-3 text-sm">Gözlem zamanı, kayıt kimliği, alıcı/defter sahibi, satıcı, tutar, para birimi ve varsa vade. Kimlikler yalnız kayıt bağlamak içindir. Model mutlak tutar yerine geçmişe göre oranları kullanır. Hedefteki önceki etiketsiz kayıtlar geçmiş bağlamını günceller; model ağırlıkları ve eşik değişmez.</p><p className="mt-3 text-sm">FinRCA bir geçmiş görünümüdür; ödeme öncesi gerçek zamanlı doğrulama değildir. Veri seti incelenecek başlangıç kaydını verir. Ödeme/banka/muhasebe başlangıçlı vakalar bu fatura modelinde kapsam dışıdır. Bütün defter için doğrulanmış precision/recall iddia edilmez.</p><a className="mt-3 inline-block text-sm underline" href="/api/research/portable-invoices/schema" download="ortak-fatura-semasi.json">Ortak şema tanımını indir</a></details>
      <div className="flex flex-wrap gap-2" aria-label="Ortak model inceleme kaynağı">{data.cohorts.map(c => <Button key={c.kind + c.seed} variant={cohort === `${c.kind}_${c.seed}` ? 'default' : 'outline'} aria-pressed={cohort === `${c.kind}_${c.seed}`} onClick={() => setCohort(`${c.kind}_${c.seed}`)}>{c.kind === 'finrca' ? 'FinRCA' : 'SynB2B'} {String(c.seed).slice(-2)}</Button>)}</div>
      <Queue cohort={cohort} model={data.model_sha256} threshold={data.threshold} key={cohort} />
      <a className="inline-block text-sm underline" href="/api/research/portable-invoices" download="tek-model-kaynaklar-arasi-rapor.json">Aynı modelle bütün kaynakların raporu</a>
    </div>}</Loadable>
  </Section>
}
