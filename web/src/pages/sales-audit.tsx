import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { PageHeader } from '@/components/layout/app-shell'
import { SalesExplanation } from '@/components/sales-explanation'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatAmount, formatInteger, formatPercent, formatScore } from '@/lib/format'

type Metric = { precision: number; recall: number; f1: number; average_precision: number; review_fraction: number }
type Operating = Metric & { tp: number; fp: number; fn: number; tn: number; threshold: number }
type Role = { rows: number; positives: number; salespeople: number }
type Point = 'calibration_max_f1' | 'fixed_half' | 'calibration_recall90' | 'calibration_precision90'
type Report = {
  version: string; primary_method: string; primary_point: string; precision_recall_target_met: boolean; case_seed: number; source_url: string
  source_audit: { raw_rows: number; unlabelled_rows: number; canonical_labelled_rows: number; canonical_fraud: number; same_label_duplicate_rows_excluded: number; ambiguous_labelled_rows_excluded: number }
  role_audit: { train: Role; calibration: Role; test: Role; reference_rows: number }
  mean_metrics: Record<Point, Record<string, Metric>>
  runs: { seed: number; metrics: Record<Point, Record<string, Operating>>; test_profile_coverage: number; changes_vs_v1?: Record<string, number> }[]
  selection?: { chosen: string; oof_ap: Record<string, number> }
  comparison_vs_v1?: { mean_delta_pp: Record<string, number>; bootstrap: { intervals: Record<string, { lower: number; upper: number }> } }
  bootstrap: { intervals: Record<string, { lower: number; upper: number }> }
}
type Outcome = 'all' | 'tp' | 'fp' | 'fn' | 'tn'
type Change = 'all' | 'new_tp' | 'lost_tp' | 'new_fp' | 'removed_fp' | 'same'
type Case = { source_row: number; ID: string; Prod: string; Quant: number | null; Val: number | null; Insp: string; score: number; threshold: number; outcome: Exclude<Outcome, 'all'>; unit_value: number | null; reference_unit_value: number | null; profile_support: number; unit_abs_z: number | null; change?: Change; previous_score?: number; previous_threshold?: number; conditional_reference_unit_value?: number | null }
type Cases = { version: string; case_seed: number; primary_point: string; total: number; page: number; counts: Record<Exclude<Outcome, 'all'>, number>; rows: Case[]; change_counts?: Partial<Record<Change, number>> }
const METHODS: Record<string, string> = { profile_catboost: 'V1 ürün bağlamlı CatBoost', raw_catboost: 'Aynı CatBoost · bağlam eklenmeden', selected_single: 'Eğitimde seçilen tek model', distribution_catboost: 'Dağılım bağlamlı CatBoost', recall_catboost: 'Dağılım bağlamlı CatBoost · ağırlıklı', distribution_lightgbm: 'Dağılım bağlamlı LightGBM', distribution_extra_trees: 'Dağılım bağlamlı ExtraTrees', mean_boosting: 'Üç boosting ortalaması', mean_all: 'Dört yeni öğrenici ortalaması', isolation_forest: 'Isolation Forest', unit_deviation: 'Birim tutar sapması' }
const POINTS: Record<Point, string> = { calibration_max_f1: 'Doğrulamada en yüksek F1', fixed_half: 'Sabit 0,5', calibration_recall90: 'Doğrulamada %90 recall', calibration_precision90: 'Doğrulamada %90 precision' }
const OUTCOMES: Record<Outcome, string> = { all: 'Bütün kayıtlar', tp: 'Doğru tespit', fp: 'Yanlış alarm', fn: 'Kaçırılan', tn: 'Doğru normal' }
const CHANGES: Record<Change, string> = { all: 'Bütün değişimler', new_tp: 'Yeni yakalanan', lost_tp: 'Yeni kaçırılan', new_fp: 'Ek yanlış alarm', removed_fp: 'Giderilen yanlış alarm', same: 'Karar aynı' }
const pct = (n: number) => formatPercent(n, 2)

function CaseBrowser({ seed, version }: { seed: number; version: string }) {
  const [filter, setFilter] = useState<{ outcome: Outcome; page: number; change: Change }>({ outcome: 'all', page: 1, change: 'all' })
  const v2 = version === 'v2'
  const endpoint = v2 ? '/api/research/sales-audit-v2' : '/api/research/sales-audit'
  const request = useApi<Cases>(`${endpoint}/cases?outcome=${filter.outcome}&page=${filter.page}&limit=10${v2 ? `&change=${filter.change}` : ''}`)
  const mismatch = request.data && (request.data.version !== `sales_audit_${version}` || request.data.case_seed !== seed || request.data.primary_point !== 'calibration_max_f1')
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Satış kayıtları beklenen deneyle uyuşmuyor.') : request.error }
  return <Section title="Denetim dökümü" description={`Önceden seçilen tohum ${seed} · ana yöntem ve F1 eşiği. Yukarıdaki eşik karşılaştırması bu kayıtların kararını değiştirmez.`}>
    <Loadable state={state}>{data => <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="Satış karar filtresi">{(['tp', 'fp', 'fn', 'tn'] as const).map(key => <Button key={key} variant={filter.outcome === key ? 'default' : 'outline'} className="h-auto flex-col items-start gap-1 px-4 py-3" aria-pressed={filter.outcome === key} onClick={() => setFilter({ outcome: key, page: 1, change: 'all' })}><span>{OUTCOMES[key]}</span><span className="text-2xl tabular-nums">{formatInteger(data.counts[key])}</span></Button>)}</div>
      {v2 && data.change_counts && <div className="flex flex-wrap gap-2" aria-label="V1 karar değişimi">{(['new_tp', 'lost_tp', 'new_fp', 'removed_fp'] as const).map(key => <Button key={key} variant={filter.change === key ? 'default' : 'outline'} aria-pressed={filter.change === key} onClick={() => setFilter({ outcome: 'all', change: key, page: 1 })}>{CHANGES[key]} · {data.change_counts![key]}</Button>)}</div>}
      <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-medium">{filter.change === 'all' ? OUTCOMES[filter.outcome] : CHANGES[filter.change]} · {formatInteger(data.total)} kayıt</p><Button variant="outline" size="sm" aria-pressed={filter.outcome === 'all' && filter.change === 'all'} onClick={() => setFilter({ outcome: 'all', page: 1, change: 'all' })}>Bütün kayıtlar</Button></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[65rem] text-left text-sm" aria-label="Satış raporu kayıtları"><caption className="mb-2 text-left text-muted-foreground">Skora göre azalan sıra. Kaynak satırı, fatura numarası değildir. Para birimi kaynakta belirtilmez.</caption><thead><tr>{['Kaynak satırı / temsilci', 'Ürün', 'Miktar', 'Tutar', 'Birim tutar', 'Ürün medyanı', 'Kaynak etiketi', 'Skor / eşik', 'Karar', ...(v2 ? ['V1 → V2 değişimi'] : [])].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{data.rows.map(row => <tr key={row.source_row}><th scope="row" className="p-2 font-normal tabular-nums">{row.source_row}<span className="block text-xs text-muted-foreground">{row.ID}</span></th><td className="p-2">{row.Prod}</td><td className="p-2">{formatAmount(row.Quant)}</td><td className="p-2">{formatAmount(row.Val)}</td><td className="p-2">{formatAmount(row.unit_value)}</td><td className="p-2">{formatAmount(row.reference_unit_value)}<span className="block text-xs text-muted-foreground">{formatInteger(row.profile_support)} referans kaydı</span>{v2 && row.conditional_reference_unit_value != null && <span className="block text-xs text-muted-foreground">Miktar grubu: {formatAmount(row.conditional_reference_unit_value)}</span>}</td><td className="p-2 font-medium">{row.Insp}</td><td className="p-2 tabular-nums">{formatScore(row.score)} / {formatScore(row.threshold)}</td><td className="p-2 font-medium">{OUTCOMES[row.outcome]}{v2 && <SalesExplanation sourceRow={row.source_row} />}</td>{v2 && <td className="p-2">{CHANGES[row.change || 'same']}<span className="block text-xs text-muted-foreground">V1 skor/eşik: {formatScore(row.previous_score)} / {formatScore(row.previous_threshold)}</span></td>}</tr>)}</tbody></table></div>
      {data.rows.length === 0 && <p className="text-sm">Bu filtrede kayıt yok.</p>}
      <Pagination page={filter.page} pageSize={10} total={data.total} onPage={page => setFilter({ ...filter, page })} />
      <p className="text-xs text-muted-foreground">“fraud” ve “ok”, yayıncının denetim etiketleridir; modelden üretilmedi. Birim tutar farkı model bağlamıdır, tek başına hile gerekçesi değildir. “–” kaynakta eksik değer veya yeterli ürün referansı bulunmadığını gösterir. Skor, kalibre edilmiş hile olasılığı değildir.</p>
    </div>}</Loadable>
  </Section>
}

export function SalesAuditPage() {
  const [params, setParams] = useSearchParams()
  const version = params.get('version') === 'v2' ? 'v2' : 'v1'
  const v2 = version === 'v2'
  const endpoint = v2 ? '/api/research/sales-audit-v2' : '/api/research/sales-audit'
  const request = useApi<Report>(endpoint)
  const mismatch = request.data && (request.data.version !== `sales_audit_${version}` || request.data.primary_method !== (v2 ? 'selected_single' : 'profile_catboost'))
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Satış denetimi raporu beklenen deney sürümüyle uyuşmuyor.') : request.error }
  const [point, setPoint] = useState<Point>('calibration_max_f1')
  return <>
    <PageHeader title="Etiketli satış denetimi" description="DMwR2 sales · satış temsilcilerinin ürün, miktar ve tutar raporlarında yayıncı denetim etiketlerini tahmin ediyoruz." />
    <div className="flex flex-wrap gap-2" aria-label="Satış deney sürümü"><Button variant={!v2 ? 'default' : 'outline'} aria-pressed={!v2} onClick={() => { setParams({ version: 'v1' }); setPoint('calibration_max_f1') }}>V1 · ilk değerlendirme</Button><Button variant={v2 ? 'default' : 'outline'} aria-pressed={v2} onClick={() => { setParams({ version: 'v2' }); setPoint('calibration_max_f1') }}>V2 · geliştirme karşılaştırması</Button></div>
    <Loadable state={state}>{report => {
      const main = report.mean_metrics.calibration_max_f1[report.primary_method]
      const activePoint = report.mean_metrics[point] ? point : 'calibration_max_f1'
      const intervals = report.bootstrap.intervals
      const range = (key: string) => `${pct(intervals[key].lower)} … ${pct(intervals[key].upper)}`
      return <div className="flex min-w-0 flex-col gap-5">
        <Alert><AlertTitle>{v2 ? 'Geliştirme karşılaştırması: V1’in görülmüş testi' : 'Ölçüm: daha önce görülmeyen satış temsilcileri'}</AlertTitle><AlertDescription>{formatInteger(report.role_audit.test.rows)} denetlenmiş test raporu, {report.role_audit.test.positives} “fraud” etiketi, {report.role_audit.test.salespeople} temsilci. {v2 && 'V2 tasarımı V1 sonuçlarından sonra yapıldı; yeni bağımsız kör test değildir. '}Aynı test kayıtlarında üç eğitim tohumu çalıştı; kayıt sayıları toplanmaz. Önceden belirlenen birlikte %90 precision / recall hedefi {report.precision_recall_target_met ? 'sağlandı' : 'sağlanmadı'}.</AlertDescription></Alert>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatTile label="Precision" value={pct(main.precision)} hint={`Alarmın doğru çıkma oranı · koşullu %95 aralık ${range('precision')}`} /><StatTile label="Recall" value={pct(main.recall)} hint={`Etiketli anomalilerin bulunma oranı · koşullu %95 aralık ${range('recall')}`} /><StatTile label="F1" value={pct(main.f1)} hint="Üç eğitim tohumu ortalaması · doğrulamada seçilen F1 eşiği" /><StatTile label="Average precision · AP" value={pct(main.average_precision)} hint="Skor sıralaması ölçümü; accuracy veya recall değildir" /></div>
        <Section title="Aynı veride model karşılaştırması" description={v2 ? `Ana aile yalnız eğitim temsilcilerindeki üç OOF katının AP’siyle seçildi: ${METHODS[report.selection!.chosen]}. Birleşimler ikincil karşılaştırmadır. V1 ağırlıkları ve karar eşikleri korunur.` : 'Ana yöntem testten önce ürün bağlamlı CatBoost olarak sabitlendi. Bağlam eklenmeyen CatBoost aynı kapasitededir; diğer iki yöntem sınıf etiketi olmadan skor öğrenir, eşiklerinde doğrulama etiketleri kullanılır.'}>
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap gap-2" aria-label="Satış karar eşiği">{(Object.keys(report.mean_metrics) as Point[]).map(key => <Button key={key} variant={activePoint === key ? 'default' : 'outline'} aria-pressed={activePoint === key} onClick={() => setPoint(key)}>{POINTS[key]}</Button>)}</div>
            <div className="overflow-x-auto"><table className="w-full min-w-[43rem] text-left text-sm" aria-label="Satış modelleri"><caption className="mb-2 text-left">{POINTS[activePoint]} · üç tohum ortalaması</caption><thead><tr>{['Yöntem', 'Precision', 'Recall', 'F1', 'AP', 'Alarm oranı'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(report.mean_metrics[activePoint]).map(([name, m]) => <tr key={name} className={name === report.primary_method ? 'bg-muted/50' : ''}><th scope="row" className="p-2 font-medium">{METHODS[name]}{name === report.primary_method ? ' · ana yöntem' : ''}</th><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m.f1)}</td><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pct(m.review_fraction)}</td></tr>)}</tbody></table></div>
            <p className="text-sm text-muted-foreground">%90 hedef eşikleri yalnız doğrulamada seçilir; testte aynı recall garanti edilmez. Yüksek recall daha fazla yanlış alarm getirebilir. {!v2 && 'Sabit 0,5, Isolation Forest ve tutar sapmasında eğitim referans yüzdeliğidir; bu iki skor olasılık değildir.'}</p>
            <p className="text-sm">Ham CatBoost’a göre ortalama AP farkı: {((main.average_precision - report.mean_metrics.calibration_max_f1.raw_catboost.average_precision) * 100).toFixed(2)} puan. Temsilci bootstrap koşullu %95 aralığı {intervals.ap_gain_vs_raw_pp.lower.toFixed(2)} … {intervals.ap_gain_vs_raw_pp.upper.toFixed(2)} puan. Bu koşullu karşılaştırma bağımsız genelleme kanıtı değildir.</p>
            <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Her eğitim tohumunda doğru tespit ve kaçırma</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[37rem] text-left text-sm" aria-label="Satış eğitim tohumları"><caption className="mb-2 text-left">Ana yöntem · {POINTS[activePoint]} · aynı {formatInteger(report.role_audit.test.rows)} kayıt</caption><thead><tr>{['Tohum', 'Eşik', 'Precision', 'Recall', 'TP', 'FP', 'FN', 'TN'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.runs.map(run => { const m = run.metrics[activePoint][report.primary_method]; return <tr key={run.seed}><th className="p-2">{run.seed}</th><td className="p-2">{formatScore(m.threshold)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{m.tp}</td><td className="p-2">{m.fp}</td><td className="p-2">{m.fn}</td><td className="p-2">{m.tn}</td></tr> })}</tbody></table></div></details>
          </div>
        </Section>
        {report.comparison_vs_v1 && <Section title="V1 → V2 · aynı raporlarda değişim" description="Geliştirme karşılaştırması; iki sürümün kendi doğrulamada seçilen F1 eşikleri kullanılır. Yeni yakalananlar kadar yeni kaçırılanlar da gösterilir.">
          <div className="flex flex-col gap-3 text-sm">
            <p>Ortalama precision farkı {report.comparison_vs_v1.mean_delta_pp.precision.toFixed(2)}, recall farkı {report.comparison_vs_v1.mean_delta_pp.recall.toFixed(2)}, F1 farkı {report.comparison_vs_v1.mean_delta_pp.f1.toFixed(2)}, AP farkı {report.comparison_vs_v1.mean_delta_pp.average_precision.toFixed(2)} yüzde puan.</p>
            <p>AP farkı için temsilci bootstrap koşullu %95 aralığı {report.comparison_vs_v1.bootstrap.intervals.ap_delta_pp.lower.toFixed(2)} … {report.comparison_vs_v1.bootstrap.intervals.ap_delta_pp.upper.toFixed(2)} puan. Model/aile seçimi ve yeniden eğitim belirsizliğini içermez.</p>
            <div className="overflow-x-auto"><table className="w-full min-w-[32rem] text-left" aria-label="V1 V2 karar değişimleri"><thead><tr>{['Tohum', 'Yeni yakalanan', 'Yeni kaçırılan', 'Ek yanlış alarm', 'Giderilen yanlış alarm'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.runs.map(run => <tr key={run.seed}><th className="p-2">{run.seed}</th>{(['new_tp', 'lost_tp', 'new_fp', 'removed_fp'] as const).map(key => <td className="p-2" key={key}>{run.changes_vs_v1![key]}</td>)}</tr>)}</tbody></table></div>
            <details className="rounded-lg border p-3"><summary className="cursor-pointer font-medium">Eğitim içindeki model seçimi</summary><p className="my-3">Beş tek öğreniciden en yüksek eğitim OOF AP’si seçildi; bunlar iyimser olabilen seçim skorlarıdır. Test ölçümü değildir. Bütün ürün dağılımları her katın yalnız eğitim temsilcilerinden yeniden öğrenildi.</p><ul className="flex flex-col gap-2">{Object.entries(report.selection!.oof_ap).map(([name, value]) => <li key={name}>{METHODS[name]}: {pct(value)} {name === report.selection!.chosen ? '· seçilen' : ''}</li>)}</ul></details>
          </div>
        </Section>}
        <CaseBrowser key={version} seed={report.case_seed} version={version} />
        <Section title="Kaynak ve ölçüm sınırı" description="Satış departmanı için alan yakınlığı var; tam fatura, satın alma zinciri veya mevzuat doğrulaması bu deneyde ölçülmez.">
          <div className="flex flex-col gap-3 text-sm">
            <p>{formatInteger(report.source_audit.raw_rows)} yayımlanmış raporun {formatInteger(report.source_audit.unlabelled_rows)} adedi “unkn” etiketli; bu kayıtlar normal sayılmadı. Denetlenmiş kayıtlardan {formatInteger(report.source_audit.same_label_duplicate_rows_excluded)} aynı giriş tekrarı ve {report.source_audit.ambiguous_labelled_rows_excluded} çelişkili etiketli satır çıkarılınca {formatInteger(report.source_audit.canonical_labelled_rows)} kayıt / {formatInteger(report.source_audit.canonical_fraud)} pozitif kaldı.</p>
            <p>Eğitim {formatInteger(report.role_audit.train.rows)}, eşik doğrulaması {formatInteger(report.role_audit.calibration.rows)}, test {formatInteger(report.role_audit.test.rows)} kayıt. Temsilciler bu üç grupta ayrıdır. Ürün medyanları yalnız eğitim temsilcilerinin {formatInteger(report.role_audit.reference_rows)} etiketli/etiketsiz ham kaydından, etiket kullanmadan hesaplandı. Mevcut fatura modelinin ağırlıkları bu farklı şemaya aktarılmadı; aynı System 1 yaklaşımı satış verisine yeniden eğitildi.</p>
            <Alert><AlertTitle>Şirket ve denetim yöntemi açıklanmıyor</AlertTitle><AlertDescription>Yazarın kaynak açıklaması “Undisclosed”. Denetlenenlerin nasıl seçildiği bilinmediği için ölçümler yalnız denetlenmiş test grubuna aittir; bütün 401 bin kayda veya başka şirketlere genellenmez. Tarih, para birimi, fatura kimliği, KDV ve ödeme bilgisi yoktur. Bu sonuç bağımsız doğrulanmış gerçek şirket hilesi veya mevzuat ihlali tespiti değildir.</AlertDescription></Alert>
            <p className="text-muted-foreground">Güven aralıkları aynı test grubunda satış temsilcilerini birlikte yeniden örnekler; yeniden eğitim, denetim seçimi ve başka şirket belirsizliğini kapsamaz. Test artık görülmüştür; sonraki iyileştirme ayrı değerlendirme tasarımı gerektirir.</p>
            <div className="flex flex-wrap gap-4"><a href={report.source_url} target="_blank" rel="noreferrer" className="underline">Yazarın veri açıklaması</a><a href={endpoint} download="etiketli-satis-denetimi.json" className="underline">Bütün model sonuçlarını indir</a></div>
          </div>
        </Section>
      </div>
    }}</Loadable>
  </>
}
