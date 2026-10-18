import { useState } from 'react'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatAmount, formatInteger, formatPercent, formatScore } from '@/lib/format'

type Metric = { precision: number; recall: number; f1: number; average_precision: number; review_fraction: number }
type Operating = Metric & { tp: number; fp: number; fn: number; tn: number; threshold: number }
type Role = { rows: number; positives: number; salespeople: number }
type Point = 'calibration_max_f1' | 'fixed_half' | 'calibration_recall90'
type Report = {
  version: string; primary_method: string; primary_point: string; precision_recall_target_met: boolean; case_seed: number; source_url: string
  source_audit: { raw_rows: number; unlabelled_rows: number; canonical_labelled_rows: number; canonical_fraud: number; same_label_duplicate_rows_excluded: number; ambiguous_labelled_rows_excluded: number }
  role_audit: { train: Role; calibration: Role; test: Role; reference_rows: number }
  mean_metrics: Record<Point, Record<string, Metric>>
  runs: { seed: number; metrics: Record<Point, Record<string, Operating>>; test_profile_coverage: number }[]
  bootstrap: { intervals: Record<string, { lower: number; upper: number }> }
}
type Outcome = 'all' | 'tp' | 'fp' | 'fn' | 'tn'
type Case = { source_row: number; ID: string; Prod: string; Quant: number | null; Val: number | null; Insp: string; score: number; threshold: number; outcome: Exclude<Outcome, 'all'>; unit_value: number | null; reference_unit_value: number | null; profile_support: number; unit_abs_z: number | null }
type Cases = { version: string; case_seed: number; primary_point: string; total: number; page: number; counts: Record<Exclude<Outcome, 'all'>, number>; rows: Case[] }
const METHODS: Record<string, string> = { profile_catboost: 'Ürün bağlamlı CatBoost · ana yöntem', raw_catboost: 'Aynı CatBoost · bağlam eklenmeden', isolation_forest: 'Isolation Forest', unit_deviation: 'Birim tutar sapması' }
const POINTS: Record<Point, string> = { calibration_max_f1: 'Doğrulamada en yüksek F1', fixed_half: 'Sabit 0,5', calibration_recall90: 'Doğrulamada %90 recall' }
const OUTCOMES: Record<Outcome, string> = { all: 'Bütün kayıtlar', tp: 'Doğru tespit', fp: 'Yanlış alarm', fn: 'Kaçırılan', tn: 'Doğru normal' }
const pct = (n: number) => formatPercent(n, 2)

function CaseBrowser({ seed }: { seed: number }) {
  const [filter, setFilter] = useState<{ outcome: Outcome; page: number }>({ outcome: 'all', page: 1 })
  const request = useApi<Cases>(`/api/research/sales-audit/cases?outcome=${filter.outcome}&page=${filter.page}&limit=10`)
  const mismatch = request.data && (request.data.version !== 'sales_audit_v1' || request.data.case_seed !== seed || request.data.primary_point !== 'calibration_max_f1')
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Satış kayıtları beklenen deneyle uyuşmuyor.') : request.error }
  return <Section title="Denetim dökümü" description={`Önceden seçilen tohum ${seed} · ana yöntem ve F1 eşiği. Yukarıdaki eşik karşılaştırması bu kayıtların kararını değiştirmez.`}>
    <Loadable state={state}>{data => <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="Satış karar filtresi">{(['tp', 'fp', 'fn', 'tn'] as const).map(key => <Button key={key} variant={filter.outcome === key ? 'default' : 'outline'} className="h-auto flex-col items-start gap-1 px-4 py-3" aria-pressed={filter.outcome === key} onClick={() => setFilter({ outcome: key, page: 1 })}><span>{OUTCOMES[key]}</span><span className="text-2xl tabular-nums">{formatInteger(data.counts[key])}</span></Button>)}</div>
      <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-medium">{OUTCOMES[filter.outcome]} · {formatInteger(data.total)} kayıt</p><Button variant="outline" size="sm" aria-pressed={filter.outcome === 'all'} onClick={() => setFilter({ outcome: 'all', page: 1 })}>Bütün kayıtlar</Button></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[65rem] text-left text-sm" aria-label="Satış raporu kayıtları"><caption className="mb-2 text-left text-muted-foreground">Skora göre azalan sıra. Kaynak satırı, fatura numarası değildir. Para birimi kaynakta belirtilmez.</caption><thead><tr>{['Kaynak satırı / temsilci', 'Ürün', 'Miktar', 'Tutar', 'Birim tutar', 'Ürün medyanı', 'Kaynak etiketi', 'Skor / eşik', 'Karar'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{data.rows.map(row => <tr key={row.source_row}><th scope="row" className="p-2 font-normal tabular-nums">{row.source_row}<span className="block text-xs text-muted-foreground">{row.ID}</span></th><td className="p-2">{row.Prod}</td><td className="p-2">{formatAmount(row.Quant)}</td><td className="p-2">{formatAmount(row.Val)}</td><td className="p-2">{formatAmount(row.unit_value)}</td><td className="p-2">{formatAmount(row.reference_unit_value)}<span className="block text-xs text-muted-foreground">{formatInteger(row.profile_support)} referans kaydı</span></td><td className="p-2 font-medium">{row.Insp}</td><td className="p-2 tabular-nums">{formatScore(row.score)} / {formatScore(row.threshold)}</td><td className="p-2 font-medium">{OUTCOMES[row.outcome]}</td></tr>)}</tbody></table></div>
      {data.rows.length === 0 && <p className="text-sm">Bu filtrede kayıt yok.</p>}
      <Pagination page={filter.page} pageSize={10} total={data.total} onPage={page => setFilter({ ...filter, page })} />
      <p className="text-xs text-muted-foreground">“fraud” ve “ok”, yayıncının denetim etiketleridir; modelden üretilmedi. Birim tutar farkı model bağlamıdır, tek başına hile gerekçesi değildir. “–” kaynakta eksik değer veya yeterli ürün referansı bulunmadığını gösterir. Skor, kalibre edilmiş hile olasılığı değildir.</p>
    </div>}</Loadable>
  </Section>
}

export function SalesAuditPage() {
  const request = useApi<Report>('/api/research/sales-audit')
  const mismatch = request.data && (request.data.version !== 'sales_audit_v1' || request.data.primary_method !== 'profile_catboost')
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Satış denetimi raporu beklenen deney sürümüyle uyuşmuyor.') : request.error }
  const [point, setPoint] = useState<Point>('calibration_max_f1')
  return <>
    <PageHeader title="Etiketli satış denetimi" description="DMwR2 sales · satış temsilcilerinin ürün, miktar ve tutar raporlarında yayıncı denetim etiketlerini tahmin ediyoruz." />
    <Loadable state={state}>{report => {
      const main = report.mean_metrics.calibration_max_f1.profile_catboost
      const intervals = report.bootstrap.intervals
      const range = (key: string) => `${pct(intervals[key].lower)} … ${pct(intervals[key].upper)}`
      return <div className="flex min-w-0 flex-col gap-5">
        <Alert><AlertTitle>Ölçüm: daha önce görülmeyen satış temsilcileri</AlertTitle><AlertDescription>{formatInteger(report.role_audit.test.rows)} denetlenmiş test raporu, {report.role_audit.test.positives} “fraud” etiketi, {report.role_audit.test.salespeople} temsilci. Aynı test kayıtlarında üç eğitim tohumu çalıştı; kayıt sayıları toplanmaz. Önceden belirlenen birlikte %90 precision / recall hedefi {report.precision_recall_target_met ? 'sağlandı' : 'sağlanmadı'}.</AlertDescription></Alert>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatTile label="Precision" value={pct(main.precision)} hint={`Alarmın doğru çıkma oranı · koşullu %95 aralık ${range('precision')}`} /><StatTile label="Recall" value={pct(main.recall)} hint={`Etiketli anomalilerin bulunma oranı · koşullu %95 aralık ${range('recall')}`} /><StatTile label="F1" value={pct(main.f1)} hint="Üç eğitim tohumu ortalaması · doğrulamada seçilen F1 eşiği" /><StatTile label="Average precision · AP" value={pct(main.average_precision)} hint="Skor sıralaması ölçümü; accuracy veya recall değildir" /></div>
        <Section title="Aynı veride model karşılaştırması" description="Ana yöntem testten önce ürün bağlamlı CatBoost olarak sabitlendi. Bağlam eklenmeyen CatBoost aynı kapasitededir; diğer iki yöntem sınıf etiketi olmadan skor öğrenir, eşiklerinde doğrulama etiketleri kullanılır.">
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap gap-2" aria-label="Satış karar eşiği">{(Object.keys(POINTS) as Point[]).map(key => <Button key={key} variant={point === key ? 'default' : 'outline'} aria-pressed={point === key} onClick={() => setPoint(key)}>{POINTS[key]}</Button>)}</div>
            <div className="overflow-x-auto"><table className="w-full min-w-[43rem] text-left text-sm" aria-label="Satış modelleri"><caption className="mb-2 text-left">{POINTS[point]} · üç tohum ortalaması</caption><thead><tr>{['Yöntem', 'Precision', 'Recall', 'F1', 'AP', 'Alarm oranı'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(report.mean_metrics[point]).map(([name, m]) => <tr key={name} className={name === report.primary_method ? 'bg-muted/50' : ''}><th scope="row" className="p-2 font-medium">{METHODS[name]}</th><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m.f1)}</td><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pct(m.review_fraction)}</td></tr>)}</tbody></table></div>
            <p className="text-sm text-muted-foreground">%90 recall eşiği yalnız doğrulamada seçilir; testte aynı recall garanti edilmez. Yüksek recall daha fazla yanlış alarm getirebilir. Sabit 0,5, Isolation Forest ve tutar sapmasında eğitim referans yüzdeliğidir; bu iki skor olasılık değildir.</p>
            <p className="text-sm">Bağlamın ortalama AP farkı: {((main.average_precision - report.mean_metrics.calibration_max_f1.raw_catboost.average_precision) * 100).toFixed(2)} puan. Temsilci bootstrap koşullu %95 aralığı {intervals.ap_gain_vs_raw_pp.lower.toFixed(2)} … {intervals.ap_gain_vs_raw_pp.upper.toFixed(2)} puan; sıfır içerdiği için kesin üstünlük kanıtı değildir.</p>
            <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Her eğitim tohumunda doğru tespit ve kaçırma</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[37rem] text-left text-sm" aria-label="Satış eğitim tohumları"><caption className="mb-2 text-left">Ana yöntem · {POINTS[point]} · aynı {formatInteger(report.role_audit.test.rows)} kayıt</caption><thead><tr>{['Tohum', 'Eşik', 'Precision', 'Recall', 'TP', 'FP', 'FN', 'TN'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.runs.map(run => { const m = run.metrics[point].profile_catboost; return <tr key={run.seed}><th className="p-2">{run.seed}</th><td className="p-2">{formatScore(m.threshold)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{m.tp}</td><td className="p-2">{m.fp}</td><td className="p-2">{m.fn}</td><td className="p-2">{m.tn}</td></tr> })}</tbody></table></div></details>
          </div>
        </Section>
        <CaseBrowser seed={report.case_seed} />
        <Section title="Kaynak ve ölçüm sınırı" description="Satış departmanı için alan yakınlığı var; tam fatura, satın alma zinciri veya mevzuat doğrulaması bu deneyde ölçülmez.">
          <div className="flex flex-col gap-3 text-sm">
            <p>{formatInteger(report.source_audit.raw_rows)} yayımlanmış raporun {formatInteger(report.source_audit.unlabelled_rows)} adedi “unkn” etiketli; bu kayıtlar normal sayılmadı. Denetlenmiş kayıtlardan {formatInteger(report.source_audit.same_label_duplicate_rows_excluded)} aynı giriş tekrarı ve {report.source_audit.ambiguous_labelled_rows_excluded} çelişkili etiketli satır çıkarılınca {formatInteger(report.source_audit.canonical_labelled_rows)} kayıt / {formatInteger(report.source_audit.canonical_fraud)} pozitif kaldı.</p>
            <p>Eğitim {formatInteger(report.role_audit.train.rows)}, eşik doğrulaması {formatInteger(report.role_audit.calibration.rows)}, test {formatInteger(report.role_audit.test.rows)} kayıt. Temsilciler bu üç grupta ayrıdır. Ürün medyanları yalnız eğitim temsilcilerinin {formatInteger(report.role_audit.reference_rows)} etiketli/etiketsiz ham kaydından, etiket kullanmadan hesaplandı. Mevcut fatura modelinin ağırlıkları bu farklı şemaya aktarılmadı; aynı System 1 yaklaşımı satış verisine yeniden eğitildi.</p>
            <Alert><AlertTitle>Şirket ve denetim yöntemi açıklanmıyor</AlertTitle><AlertDescription>Yazarın kaynak açıklaması “Undisclosed”. Denetlenenlerin nasıl seçildiği bilinmediği için ölçümler yalnız denetlenmiş test grubuna aittir; bütün 401 bin kayda veya başka şirketlere genellenmez. Tarih, para birimi, fatura kimliği, KDV ve ödeme bilgisi yoktur. Bu sonuç bağımsız doğrulanmış gerçek şirket hilesi veya mevzuat ihlali tespiti değildir.</AlertDescription></Alert>
            <p className="text-muted-foreground">Güven aralıkları aynı test grubunda satış temsilcilerini birlikte yeniden örnekler; yeniden eğitim, denetim seçimi ve başka şirket belirsizliğini kapsamaz. Test artık görülmüştür; sonraki iyileştirme ayrı değerlendirme tasarımı gerektirir.</p>
            <div className="flex flex-wrap gap-4"><a href={report.source_url} target="_blank" rel="noreferrer" className="underline">Yazarın veri açıklaması</a><a href="/api/research/sales-audit" download="etiketli-satis-denetimi.json" className="underline">Bütün model sonuçlarını indir</a></div>
          </div>
        </Section>
      </div>
    }}</Loadable>
  </>
}
