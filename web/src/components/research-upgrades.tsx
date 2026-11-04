import { useState } from 'react'
import { Loadable, Section } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

type Range = { mean: number; min: number; max: number }
type Row = {
  kind: string; view: string; learner: string
  precision: Range; recall: Range; average_precision: Range
  false_alarms_per_10000_negatives: Range
  budget_1pct_recall: number; budget_5pct_recall: number
  training_seed_ap_sd: number
}
type Joint = {
  version: string; promoted: boolean; fits: number; unique_test_records: number
  train_rows: number; calibration_rows: number; training_seeds: number[]
  feature_counts: Record<string, number>; summary: Row[]; acceptance_met: boolean
  equal_world_seed_ap_delta_vs_hgb: number
  equal_world_seed_ap_delta_full_vs_base_catboost: number
  stress: { kind: string; full_recall: number; context_removed_recall: number }[]
}
const labels: Record<string, string> = { base: 'Önceki girdiler', pairs: 'Benzer fatura geçmişi', history: 'İşlem ve banka geçmişi', full: 'Bütün geçmiş bilgileri' }
const percent = (v: number) => formatPercent(v, 2)
const points = (v: number) => `${(v * 100).toFixed(2)} yüzde puan`

export function JointFinanceV3Results() {
  const state = useApi<Joint>('/api/research/joint-finance-v3')
  const [kind, setKind] = useState('synb2b')
  return <Section title="Yeni deney · geçmiş bilgisinin katkısı ve eğitim kararlılığı" description="Dört girdi grubu, iki model ve üç eğitim tekrarı; yeni kalibrasyon ve test kayıtları.">
    <Loadable state={{ ...state, data: state.error ? undefined : state.data }}>{data => {
      if (data.version !== 'joint_finance_v3' || data.promoted !== false || data.fits !== 24 || data.training_seeds.length !== 3 || data.feature_counts.full !== 232) return <p role="alert">Yeni deneyin kimliği doğrulanamadı.</p>
      const rows = data.summary.filter(row => row.kind === kind)
      return <div className="space-y-4">
        <p className="text-sm"><strong>İki kaynak da sentetik.</strong> {formatInteger(data.train_rows)} eğitim, {formatInteger(data.calibration_rows)} yeni kalibrasyon ve {formatInteger(data.unique_test_records)} farklı test kaydı kullanıldı. Üç model tekrarı test kaydı sayısını artırmaz.</p>
        <p className="rounded-lg border p-3 text-sm">Önceden belirlenen karşılaştırma hedefi <strong>{data.acceptance_met ? 'sağlandı' : 'sağlanmadı'}</strong>. Bütün girdili CatBoost’un HGB’ye ortalama AP farkı {points(data.equal_world_seed_ap_delta_vs_hgb)}; önceki girdilerle eğitilen CatBoost’a farkı {points(data.equal_world_seed_ap_delta_full_vs_base_catboost)}. Mevcut üretim modeli korunur.</p>
        <label className="block text-sm font-medium">Test kaynağı <select className="ml-2 max-w-full rounded-md border bg-background p-2" value={kind} onChange={event => setKind(event.target.value)}><option value="synb2b">SynB2B işlemleri</option><option value="finrca">FinRCA mutabakat vakaları</option></select></label>
        <div className="overflow-x-auto"><table className="w-full min-w-[54rem] text-left text-sm" aria-label="Geçmiş bilgisi ve model kararlılığı"><caption className="mb-2 text-left">Üç eğitim tohumu ve üç test grubunun ortalaması. P: alarmların doğruluğu · R: anomalilerin yakalanma oranı.</caption><thead><tr>{['Girdiler / model', 'P / R', 'AP', '10.000 normalde yanlış alarm', 'En riskli %1 / %5 incelenirse yakalama'].map(label => <th key={label} className="p-2">{label}</th>)}</tr></thead><tbody className="divide-y">{rows.map(row => <tr key={`${row.view}_${row.learner}`}><th scope="row" className="p-2 font-medium">{labels[row.view]} · {row.learner === 'hgb' ? 'HGB' : 'CatBoost'}<span className="block text-xs font-normal text-muted-foreground">{data.feature_counts[row.view]} girdi</span></th><td className="p-2">{percent(row.precision.mean)} / {percent(row.recall.mean)}<span className="block text-xs text-muted-foreground">R aralığı {percent(row.recall.min)}–{percent(row.recall.max)}</span></td><td className="p-2">{percent(row.average_precision.mean)}<span className="block text-xs text-muted-foreground">Eğitim tekrarları SD: {(row.training_seed_ap_sd * 100).toFixed(3)} puan</span></td><td className="p-2">{row.false_alarms_per_10000_negatives.mean.toLocaleString('tr-TR', { maximumFractionDigits: 1 })}</td><td className="p-2">{percent(row.budget_1pct_recall)} / {percent(row.budget_5pct_recall)}</td></tr>)}</tbody></table></div>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Geçmiş bilgisi eksik olduğunda ne oluyor?</summary><div className="mt-3 space-y-2 text-sm">{data.stress.map(row => <p key={row.kind}>{row.kind === 'synb2b' ? 'SynB2B' : 'FinRCA'}: bütün girdilerle yakalama {percent(row.full_recall)}; ek geçmiş bilgisi çıkarıldığında {percent(row.context_removed_recall)}.</p>)}<p>Bu, eğitilmiş modele uygulanan bir eksik bilgi denemesidir. FinRCA’da ek geçmiş alanları zaten bilinmiyor. Yeni şirket veya kaynaklar arası aktarım ölçümü değildir.</p></div></details>
        <p className="text-xs text-muted-foreground">Bütün yöntemler aynı eğitim kayıtlarını kullanır. Bu koşuda 300 CatBoost ağacı ve 150 HGB iterasyonu vardır; önceki V2 ile eğitim bütçesi aynı değildir. Sonuçlar önceki test yüzdeleriyle doğrudan sıralanmaz. FinRCA’da başlangıç kaydı verilir; bütün defterde vaka keşfi ölçülmez.</p>
        <a className="text-sm underline" href="/api/research/joint-finance-v3/report" download="gecmis-katkisi-kararlilik.json">Bütün sonuçları ve hata türlerini indir</a>
      </div>
    }}</Loadable>
  </Section>
}

type CartelMetric = { mean: number | null; std: number | null; n: number }
type Cartel = {
  version: string; promoted: boolean
  source_filter_counts: { raw_rows: number; labeled_rows: number; positive_rows: number }
  split: { partitions: Record<string, { rows: number; groups: number }> }
  test: { unique_rows: number; unique_groups: number; positives: number; fits: number }
  seed_summary: Record<string, Record<string, CartelMetric>>
  supplier_overlap: { pairs: Record<string, { shared_suppliers: number }> }
  paired_ap_bootstrap: { comparison: string; fit_seed: number; delta: number; lower: number | null; upper: number | null; valid_repeats: number }[]
}
const cartelNames: Record<string, string> = {
  base_catboost: 'Temel girdiler · CatBoost', base_hgb: 'Temel girdiler · HGB',
  context_catboost: 'İlişki bağlamı · CatBoost', context_hgb: 'İlişki bağlamı · HGB',
}
const nullablePercent = (value: number | null) => value === null ? 'Tanımsız' : percent(value)

export function CartelGroupedResults() {
  const state = useApi<Cartel>('/api/research/cartel-grouped-v1')
  return <Section title="Yeni gerçek veri · Avrupa kamu ihale kartelleri" description="Yedi ülkeden satın alma kayıtları; eğitim ve test kartel grupları ayrı tutuldu.">
    <Loadable state={{ ...state, data: state.error ? undefined : state.data }}>{data => {
      if (data.version !== 'cartel_grouped_v1' || data.promoted !== false || data.test.fits !== 12) return <p role="alert">Gerçek veri deneyinin kimliği doğrulanamadı.</p>
      return <div className="space-y-4">
        <p className="text-sm"><strong>Gerçek satın alma kayıtları üzerinde yeni görev.</strong> {formatInteger(data.source_filter_counts.raw_rows)} etiketli ham satırdan temel kaynak filtreleriyle {formatInteger(data.source_filter_counts.labeled_rows)} kayıt kaldı. Eğitim {formatInteger(data.split.partitions.train.rows)}, kalibrasyon {formatInteger(data.split.partitions.calibration.rows)}, test {formatInteger(data.test.unique_rows)} kayıt ve {data.test.unique_groups} kartel grubundan oluşuyor.</p>
        <p className="rounded-lg border p-3 text-sm">Etiket, belgelenmiş kartel dönemiyle ilişkili kaydı ve kartel sonrası dönemi ayırır. Her sözleşmenin ayrı bir hile hükmü değildir. Fatura modelinin ağırlıkları aktarılmadı; iki yöntem bu görev için ayrı eğitildi.</p>
        <p className="text-sm">İlişki bağlamlı CatBoost’un temel girdili CatBoost’a ortalama AP farkı {points((data.seed_summary.context_catboost.average_precision.mean ?? 0) - (data.seed_summary.base_catboost.average_precision.mean ?? 0))}. Bağlam eklemenin kazanç sağlamadığı sonuç da korunur; testte iyi çıkan yöntem sonradan ana aday yapılmaz.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm" aria-label="Gerçek kartel verisinde model karşılaştırması"><caption className="mb-2 text-left">Üç eğitim tohumu ortalaması; bütün yöntemler aynı {formatInteger(data.test.unique_rows)} farklı test kaydında değerlendirildi.</caption><thead><tr>{['Model', 'Precision / Recall', 'AP', '10.000 negatifte yanlış alarm', 'En riskli %5 incelenirse yakalama'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(data.seed_summary).map(([name, values]) => <tr key={name}><th scope="row" className="p-2 font-medium">{cartelNames[name] ?? name}</th><td className="p-2">{nullablePercent(values.precision.mean)} / {nullablePercent(values.recall.mean)}</td><td className="p-2">{nullablePercent(values.average_precision.mean)}</td><td className="p-2">{values.false_alarms_per_10000_negatives.mean?.toLocaleString('tr-TR', { maximumFractionDigits: 1 }) ?? 'Tanımsız'}</td><td className="p-2">{nullablePercent(values.top_5pct_recall.mean)}</td></tr>)}</tbody></table></div>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kazanç ve belirsizlik · kartel gruplarıyla hesaplanan aralıklar</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[36rem] text-left text-sm"><caption className="mb-2 text-left">İlişki bağlamlı CatBoost’un AP farkı; aynı kartelin kayıtları birlikte yeniden örneklendi. Aralıklar sabit modeller ve bu test gruplarına koşulludur.</caption><thead><tr>{['Eğitim tohumu', 'Karşılaştırma', 'AP farkı', '%95 aralık'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{data.paired_ap_bootstrap.map(row => <tr key={`${row.fit_seed}_${row.comparison}`}><td className="p-2">{row.fit_seed}</td><td className="p-2">{row.comparison === 'primary_vs_primary_baseline' ? 'Aynı girdili HGB' : 'Temel girdili CatBoost'}</td><td className="p-2">{points(row.delta)}</td><td className="p-2">{row.lower === null || row.upper === null ? 'Tanımsız' : `${(row.lower * 100).toFixed(2)}…${(row.upper * 100).toFixed(2)} puan`}</td></tr>)}</tbody></table></div></details>
        <p className="text-xs text-muted-foreground">Testte pozitif oranı {percent(data.test.positives / data.test.unique_rows)}; bu sonuç milyonlarca etiketsiz kayda taşınmaz. Kalibrasyon {data.split.partitions.calibration.groups} kartel grubuna dayanır. Eğitim ve testte {data.supplier_overlap.pairs.train_vs_test.shared_suppliers} ortak tedarikçi vardır; tam şirket bağımsızlığı iddia edilmez. Bu, geriye dönük tek bir grup ayrımıdır. Yayıncının bütün R çalışmasının tekrarı, geleceğe tahmin, SOTA veya gerçek fatura hilesi başarısı değildir. Üretim modeli korunur.</p>
        <a className="text-sm underline" href="/api/research/cartel-grouped-v1" download="avrupa-kartel-karsilastirmasi.json">Bütün sonuçları ve sınırları indir</a>
      </div>
    }}</Loadable>
  </Section>
}

type Discovery = {
  version: string; promoted: boolean; operational_roots: number; alarms: number; review_fraction: number
  annotated_cases: number; annotated_primary_roots_covered: number
  known_positive_cases: number; known_positive_cases_detected: number; known_positive_case_detection: number
  annotated_legitimate_exception_cases: number; alarms_on_annotated_legitimate_exceptions: number
  whole_ledger_precision: null; whole_ledger_recall: null; threshold: number
  by_entity: Record<string, { roots: number; alarms: number }>
  queue: { case_id: string; primary_entity_type: string; primary_entity_id: string; score: number; alarm: boolean }[]
}
const entityNames: Record<string, string> = { invoice: 'Fatura', payment: 'Ödeme', bank_transaction: 'Banka hareketi', gl_journal: 'Muhasebe fişi' }

export function FinrcaDiscoveryResults() {
  const state = useApi<Discovery>('/api/research/finrca-discovery-v1')
  return <Section title="Bütün kayıtları tarama · vaka listesi verilmeden" description="Yeni sentetik FinRCA defterindeki fatura, ödeme, banka hareketi ve muhasebe fişi kayıtları tarandı.">
    <Loadable state={{ ...state, data: state.error ? undefined : state.data }}>{data => {
      if (data.version !== 'finrca_discovery_v1' || data.promoted !== false || data.whole_ledger_precision !== null || data.whole_ledger_recall !== null) return <p role="alert">Tam tarama kapsamı doğrulanamadı.</p>
      return <div className="space-y-4">
        <p className="text-sm">Sistem, incelenecek vaka listesi ve etiketleri kullanmadan <strong>{formatInteger(data.operational_roots)} farklı ana kayıt</strong> bulup puanladı. Sabit eşikte {formatInteger(data.alarms)} alarm oluştu; inceleme yükü {percent(data.review_fraction)}. Mevcut V2 modeli ve eşiği kullanıldı; yeniden eğitim yapılmadı.</p>
        <p className="rounded-lg border p-3 text-sm">Tahminler kilitlendikten sonra yayıncı vakaları eşleştirildi: {formatInteger(data.annotated_cases)} vakanın {formatInteger(data.annotated_primary_roots_covered)} başlangıç kaydı taramada kapsandı. Bilinen {formatInteger(data.known_positive_cases)} pozitif vakanın {formatInteger(data.known_positive_cases_detected)} tanesi yakalandı ({percent(data.known_positive_case_detection)}). Bu, defterdeki bütün hataların recall’u değildir.</p>
        <p className="text-sm">Etiketli {formatInteger(data.annotated_legitimate_exception_cases)} meşru istisna vakasının {formatInteger(data.alarms_on_annotated_legitimate_exceptions)} tanesinde alarm var. Diğer kayıtların doğruluğu bilinmediği için <strong>defter genelinde precision ve recall hesaplanmadı</strong>. Etiketsizler normal sayılmadı.</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kayıt türlerine göre tarama ve en yüksek skorlu kayıtlar</summary><div className="mt-3 space-y-3 text-sm">{Object.entries(data.by_entity).map(([kind, counts]) => <p key={kind}>{entityNames[kind] ?? kind}: {formatInteger(counts.roots)} kayıt, {formatInteger(counts.alarms)} alarm.</p>)}<div className="overflow-x-auto"><table className="w-full min-w-[34rem] text-left text-sm" aria-label="Tam defter inceleme kuyruğu"><caption className="mb-2 text-left">En yüksek 20 model skoru; doğrulanmış hile kararı değildir. Eşik {data.threshold.toFixed(6)}.</caption><thead><tr>{['Kayıt türü', 'Kaynak kimliği', 'Skor', 'Alarm'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody>{data.queue.map(row => <tr key={row.case_id}><td className="p-2">{entityNames[row.primary_entity_type] ?? row.primary_entity_type}</td><th scope="row" className="p-2 font-normal">{row.primary_entity_id}</th><td className="p-2">{row.score.toFixed(6)}</td><td className="p-2">{row.alarm ? 'Var' : 'Yok'}</td></tr>)}</tbody></table></div></div></details>
        <p className="text-xs text-muted-foreground">Tek sentetik defter. Model, başlangıç kaydı verilmiş vakalarda eğitilmişti; tam defterdeki yanlış alarm yükü ayrıca değerlendirilmelidir. Nedensel kök neden, hukuki ihlal veya gerçek şirket başarısı ölçülmez.</p>
        <a className="text-sm underline" href="/api/research/finrca-discovery-v1" download="tam-defter-taramasi.json">Tarama kaydını ve sınırları indir</a>
      </div>
    }}</Loadable>
  </Section>
}
