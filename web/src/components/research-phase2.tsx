import { useState } from 'react'
import { Loadable, Section, StatTile } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'

type SummaryRow = { method?: string; state?: string; variant?: string; learner?: string; precision: number | null; recall: number | null; average_precision: number | null; test_rows?: number; test_positives?: number; false_alarms_per_10000_negatives?: number | null }
type Partition = { rows: number; cartel_groups?: number; suppliers?: number }
type Experiment = {
  promoted: boolean; scope: string; summary?: SummaryRow[]; acceptance_met?: boolean
  split_audits?: Record<string, { partitions: Record<string, Partition>; purged_rows: number; overlap: Record<string, Record<string, number>> }>
  unsupported?: Record<string, string>; source_audit?: { line_items: number; orders: number; suspected_orders: number }
  operational_roots?: number; annotation_sample_rows?: number; prediction_seconds?: number
  policies?: { policy: string; alarms: number; review_fraction: number; known_positive_cases: number; known_positive_detected: number; known_positive_case_detection: number; alarms_on_annotated_negatives: number; whole_ledger_precision: null; whole_ledger_recall: null }[]
  speedup?: number; old_seconds?: number; new_seconds?: number; exact_features?: boolean; exact_scores?: boolean
  time_audit?: { purged_rows: number; partitions: Record<string, { rows: number; customers: number }> }
}
type Phase2 = { version: string; promoted: boolean; fits: number; human_annotation_status: string; experiments: Record<string, Experiment> }

const pct = (value: number | null | undefined) => value == null ? 'Ölçülemedi' : `${(100 * value).toFixed(2).replace('.', ',')}%`
const count = (value: number | undefined) => value?.toLocaleString('tr-TR') ?? '—'
const names: Record<string, string> = {
  standard_catboost: 'Standart CatBoost', dropout_catboost: 'Eksik geçmişle eğitilen CatBoost', dropout_hgb: 'Eksik geçmişle eğitilen HGB', base_catboost: 'Geçmişsiz temel CatBoost', availability_fallback: 'Girdiye göre temel modele geçiş',
  old_threshold: 'Önceki sabit eşik', calibrated_5pct: 'Kalibrasyondan seçilen eşik', capacity_1pct: '%1 inceleme kapasitesi', capacity_5pct: '%5 inceleme kapasitesi',
  with_payment_type: 'Ödeme yöntemi dahil', without_payment_type: 'Ödeme yöntemi çıkarılmış', supplier_cartel_components: 'Kartel ve tedarikçi birlikte ayrılmış', forward_time: 'İleri dönem', forward_time_components: 'İleri dönem + kartel ve tedarikçi ayrımı',
}

function ResultsTable({ rows, label }: { rows: SummaryRow[]; label: string }) {
  return <div><p className="mb-2 text-sm">{label}</p><div className="overflow-x-auto" tabIndex={0}><table aria-label={label} className="w-full min-w-[38rem] text-left text-sm"><thead><tr>{['Yöntem', 'Alarm doğruluğu', 'Yakalama', 'AP'].map(h => <th className="p-2" key={h}>{h}</th>)}</tr></thead><tbody className="divide-y">{rows.map(row => <tr key={`${row.method ?? row.variant}_${row.learner ?? row.state}`}><th className="p-2 font-medium">{names[row.method ?? row.variant ?? ''] ?? row.method ?? row.variant} {row.learner === 'catboost' ? '· CatBoost' : row.learner === 'hgb' ? '· HGB' : ''}</th><td className="p-2">{pct(row.precision)}</td><td className="p-2">{pct(row.recall)}</td><td className="p-2">{pct(row.average_precision)}</td></tr>)}</tbody></table></div></div>
}

function CompletedResults({ data }: { data: Phase2 }) {
  const [context, setContext] = useState('missing')
  const [external, setExternal] = useState('supplier_cartel_components')
  const { robustness, operations, speed, cartel, dataco } = data.experiments
  const cal = operations.policies?.find(row => row.policy === 'calibrated_5pct')
  const audit = cartel.split_audits?.[external]
  return <div className="space-y-6" data-testid="phase2-results">
    <p className="text-xs text-muted-foreground sm:hidden">Tabloları yana kaydırarak diğer ölçümleri görebilirsiniz.</p>
    <div className="grid gap-3 sm:grid-cols-3">
      <StatTile label="Yeni model eğitimleri" value={count(data.fits)} hint="Üç eğitim tekrarı; test sonuçlarıyla model seçilmedi" />
      <StatTile label="Doğrulanan tarama hızlanması" value={`${speed.speedup?.toFixed(2).replace('.', ',')} kat`} hint="Bütün özellikler ve skorlar birebir aynı; tek ölçüm" />
      <StatTile label="Yeni defterde eşikle alarm yükü" value={pct(cal?.review_fraction)} hint="Kalibrasyonda seçilen eşik; yeni defterde oran değişebilir" />
    </div>
    <section className="space-y-3" aria-labelledby="phase2-operations"><h3 id="phase2-operations" className="font-semibold">İnceleme yükü ve kaçırılan bilinen vakalar</h3>
      <p className="text-sm text-muted-foreground">Yeni sentetik defterde {count(operations.operational_roots)} ana kayıt tarandı. Kapasiteli kuyruklar puana göre sıralanır; sıralamaya etiket girmez. Daha az kayıt incelemek, daha az vaka yakalamakla sonuçlanabilir.</p>
      <p className="text-sm">Defterin tamamı için doğruluk ve yakalama henüz bilinmiyor. Aşağıdaki yakalama yalnız etiketli bilinen vakalara aittir.</p>
      <div className="overflow-x-auto" tabIndex={0}><table aria-label="Tam tarama inceleme kapasitesi ve bilinen vaka yakalama" className="w-full min-w-[40rem] text-left text-sm"><thead><tr>{['Karar yöntemi', 'Alarm', 'İnceleme payı', 'Bilinen pozitifler', 'Bilinenleri yakalama'].map(h => <th key={h} className="p-2">{h}</th>)}</tr></thead><tbody className="divide-y">{operations.policies?.map(row => <tr key={row.policy}><th className="p-2 font-medium">{names[row.policy]}</th><td className="p-2">{count(row.alarms)}</td><td className="p-2">{pct(row.review_fraction)}</td><td className="p-2">{count(row.known_positive_detected)} / {count(row.known_positive_cases)}</td><td className="p-2">{pct(row.known_positive_case_detection)}</td></tr>)}</tbody></table></div>
      <p className="text-sm">Uzman etiketi bekleniyor: {count(operations.annotation_sample_rows)} kayıtlık olasılıklı örnek hazır. Alarm verilen ve verilmeyen kayıtlar, dört varlık türünde örneklendi. Ağırlıklı defter tahminleri ancak örnek bütünüyle etiketlenince hesaplanabilir.</p>
      <a className="text-sm underline" href="/api/research/phase2/review-template" download>Uzman inceleme şablonunu indir</a>
    </section>
    <section className="space-y-3" aria-labelledby="phase2-history"><h3 id="phase2-history" className="font-semibold">Eksik geçmişe dayanıklılık</h3>
      <label className="flex flex-wrap items-center gap-3 text-sm">Geçmişin durumu <select className="rounded-md border bg-background px-3 py-2" value={context} onChange={event => setContext(event.target.value)} aria-label="Geçmişin durumu"><option value="full">Tam</option><option value="partial">Alanların yarısı eksik</option><option value="missing">Tamamen eksik</option></select></label>
      <ResultsTable rows={robustness.summary?.filter(row => row.state === context) ?? []} label="İki yeni sentetik dünya ve üç eğitim tohumu ortalaması. Her yöntemin eşiği ilgili veri durumuna göre yalnız kalibrasyonda seçildi." />
      <p className="text-sm text-muted-foreground">{robustness.acceptance_met ? 'Eksik geçmiş için önceden belirlenen kabul koşulları karşılandı.' : 'Eksik geçmiş için önceden belirlenen kabul koşulları bütünüyle karşılanmadı.'} Bu sonuçlar gerçek şirket performansını göstermiyor. Sabit tam-geçmiş eşiğiyle stres sonuçları da indirilebilir raporda bulunuyor.</p>
    </section>
    <section className="space-y-3" aria-labelledby="phase2-external"><h3 id="phase2-external" className="font-semibold">Avrupa gerçek verisi · daha sıkı ayrımlar</h3>
      <label className="flex flex-wrap items-center gap-3 text-sm">Değerlendirme <select className="max-w-full rounded-md border bg-background px-3 py-2" value={external} onChange={event => setExternal(event.target.value)} aria-label="Avrupa değerlendirme ayrımı">{['supplier_cartel_components', 'forward_time', 'forward_time_components'].map(v => <option value={v} key={v}>{names[v]}</option>)}</select></label>
      <ResultsTable rows={cartel.summary?.filter(row => row.variant === external) ?? []} label={`Üç eğitim tohumu ortalaması · ${count(audit?.partitions.test.rows)} test kaydı. Dönem yılı model girdilerinden çıkarıldı.`} />
      {external !== 'supplier_cartel_components' && <p className="text-sm">2018–2021 test bölümünde pozitif etiket yok. Yakalama ve AP ölçülemiyor; bu tablo bir başarı kanıtı sayılmaz. Yanlış alarm ölçümleri tam raporda bulunuyor.</p>}
      <p className="text-sm text-muted-foreground">Kalibrasyonda {count(audit?.partitions.calibration.cartel_groups)} kartel grubu var. Eğitim/test ortaklığı: {count(audit?.overlap['train:test']?.cartel_id)} kartel, {count(audit?.overlap['train:test']?.bidder_id)} tedarikçi. Bu veri daha önce incelendi; sonuçlar geriye dönük yeniden değerlendirmedir. Yeni kör dış test olarak sunulmaz.</p>
    </section>
    <section className="space-y-3" aria-labelledby="phase2-dataco"><h3 id="phase2-dataco" className="font-semibold">DataCo · müşterileri ve dönemleri ayrılmış siparişler</h3>
      <p className="text-sm">{count(dataco.source_audit?.line_items)} satırdan {count(dataco.source_audit?.orders)} sipariş oluşturuldu. Eğitim {count(dataco.time_audit?.partitions.train.rows)}, kalibrasyon {count(dataco.time_audit?.partitions.calibration.rows)}, test {count(dataco.time_audit?.partitions.test.rows)} sipariş. Bölümler arasında müşteri ortaklığı yok.</p>
      <ResultsTable rows={dataco.summary ?? []} label="Üç eğitim tohumu ortalaması. Ödeme yönteminin etkisi önceden belirlenen ayrı deneyle ölçüldü." />
      <p className="text-sm text-muted-foreground">Hedef, hile şüphesi olarak kaydedilen sipariş durumudur; doğrulanmış fatura hilesi değildir. Durum, teslimat sonucu, gerçekleşen sevkiyat, kişisel bilgiler ve kimlikler model girdilerinden çıkarıldı. Müşteri/zaman ortaklığını kaldırmak için {count(dataco.time_audit?.purged_rows)} sipariş değerlendirme dışında kaldı.</p>
    </section>
    <p className="text-sm text-muted-foreground">Hız ölçümü: {speed.old_seconds?.toFixed(1)} → {speed.new_seconds?.toFixed(1)} saniye. Önceki kayıtlı çalışma ile tek yeni çalışma karşılaştırıldı; süre garantisi verilmez. Üretim modeli korunuyor.</p>
    <a className="text-sm underline" href="/api/research/phase2/report" download="ikinci-gelistirme-turu.json">Bütün deney sonuçlarını ve sınırlamaları indir</a>
  </div>
}

export function ResearchPhase2Results() {
  const state = useApi<Phase2>('/api/research/phase2')
  return <Section title="İkinci geliştirme turu · alarm yükü, sağlamlık ve dış veri" description="Yeni kalibrasyonlar, eksik geçmiş eğitimi, tarama hızlandırması ve gerçek veride daha sıkı kontroller.">
    <Loadable state={{ ...state, data: state.error ? undefined : state.data }}>{data => {
      if (data.version !== 'research_phase2_v1' || data.promoted !== false || !['robustness','operations','speed','cartel','dataco'].every(k => data.experiments[k]?.promoted === false) || !data.experiments.speed.exact_features || !data.experiments.speed.exact_scores || data.experiments.operations.policies?.some(p => p.whole_ledger_precision !== null || p.whole_ledger_recall !== null)) return <p role="alert">İkinci tur sonuçlarının kapsamı doğrulanamadı.</p>
      return <CompletedResults data={data} />
    }}</Loadable>
  </Section>
}
