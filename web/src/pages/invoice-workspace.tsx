import { Link, useSearchParams } from 'react-router-dom'

import { InvoicePlayground } from '@/components/invoice-playground'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'
import { CaseBrowser, type Report, type Version } from '@/pages/labeled-invoices'

const CURRENT: Version = 'v3'
const NAMES: Record<string, string> = {
  T1_vendor_injection: 'Yeni satıcı işlem patlaması',
  T2_invoice_cycling: 'Yakın tutarlı tekrar faturalar',
  T3_payment_term_manipulation: 'Ödeme vadesi değişikliği',
  T4_shell_supplier_ring: 'Ortak hesaplı satıcı ağı',
  T5_wire_redirection: 'Ödeme hesabı yönlendirmesi',
}
const pct = (value: number | null | undefined) => value == null ? '–' : formatPercent(value, 2)

function useStudy() {
  const [params] = useSearchParams()
  const version: Version = params.get('version') === 'v3' ? 'v3' : params.get('version') === 'v2' ? 'v2' : CURRENT
  const state = useApi<Report>(`/api/invoice-benchmark/report?version=${version}`)
  const mismatch = state.data && state.data.version !== version
  return { version, state: { ...state, data: state.error || mismatch ? undefined : state.data,
    error: mismatch ? new Error('Rapor seçilen model sürümüyle uyuşmuyor.') : state.error } }
}

function totals(report: Report) {
  const replicas = report.replications ?? []
  return replicas.reduce((sum, item) => {
    const m = item.all_rows_metrics[report.selected_model]
    const baseline = item.all_rows_metrics.v2_frozen ?? item.all_rows_metrics.v1_frozen
    return { rows: sum.rows + item.rows, positives: sum.positives + item.positives,
      tp: sum.tp + m.tp, fp: sum.fp + m.fp, fn: sum.fn + m.fn,
      baselineTp: sum.baselineTp + baseline.tp, baselineFp: sum.baselineFp + baseline.fp, baselineFn: sum.baselineFn + baseline.fn }
  }, { rows: 0, positives: 0, tp: 0, fp: 0, fn: 0, baselineTp: 0, baselineFp: 0, baselineFn: 0 })
}

function SourceNote() {
  return <p className="text-sm leading-relaxed text-muted-foreground">SynB2B tamamen sentetiktir. Normal/anomali etiketleri yayıncıdan ve aynı yayıncının sabit veri üreticisinden gelir. Sonuçlar gerçek şirket veya bütün satın alma zinciri başarısı değildir.</p>
}

function StudyDetails({ report, version }: { report: Report; version: Version }) {
  return <details className="rounded-lg border p-4"><summary className="cursor-pointer text-sm font-medium">Yöntem ve kaynak</summary>
    <div className="mt-3 space-y-4 text-sm text-muted-foreground">
      <p>Model ve eşik yalnız eğitim/kalibrasyonda seçilir. Beş değerlendirme ağı, dondurmadan sonra aynı yayıncı üreticisiyle oluşturulur. Her ağın geçmişi boş başlar. Etiketler tahmin girdilerine eklenmez; farklı şirketlere aktarım ölçülmez.</p>
      <p>Seçilen model: {report.selected_model}. Bu puanlar kalibre edilmiş hile olasılığı değildir.</p>
      <div className="overflow-x-auto"><table className="w-full min-w-[30rem] text-left"><caption className="mb-2 text-left font-medium text-foreground">Ağ bazında tüm kayıt sonuçları</caption><thead><tr><th className="py-2">Tohum</th><th className="px-3 py-2">Precision</th><th className="px-3 py-2">Recall</th><th className="px-3 py-2">FP</th><th className="px-3 py-2">FN</th></tr></thead><tbody className="divide-y">{report.replications?.map((item) => {
        const metric = item.all_rows_metrics[report.selected_model]
        return <tr key={item.seed}><th scope="row" className="py-2 font-normal">{item.seed}</th><td className="px-3 py-2">{pct(metric.precision)}</td><td className="px-3 py-2">{pct(metric.recall)}</td><td className="px-3 py-2">{formatInteger(metric.fp)}</td><td className="px-3 py-2">{formatInteger(metric.fn)}</td></tr>
      })}</tbody></table></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[42rem] text-left"><caption className="mb-2 text-left font-medium text-foreground">Bütün sabit adaylar · aynı 500.000 yeni işlem</caption><thead><tr><th className="py-2">Aday</th><th className="px-3 py-2">Kalibrasyon P / R</th><th className="px-3 py-2">Yeni ağlar P / R</th></tr></thead><tbody className="divide-y">{report.all_model_results.map((item) => {
        const pooled = (report.replications ?? []).reduce((sum, replica) => {
          const metric = replica.all_rows_metrics[item.name]
          return { tp: sum.tp + metric.tp, fp: sum.fp + metric.fp, fn: sum.fn + metric.fn }
        }, { tp: 0, fp: 0, fn: 0 })
        return <tr key={item.name}><th scope="row" className="py-2 font-normal">{item.name}{item.name === report.selected_model && ' · seçilen'}</th><td className="px-3 py-2">{pct(item.calibration_metrics?.precision)} / {pct(item.calibration_metrics?.recall)}</td><td className="px-3 py-2">{pct(pooled.tp / (pooled.tp + pooled.fp))} / {pct(pooled.tp / (pooled.tp + pooled.fn))}</td></tr>
      })}</tbody></table></div>
      <p className="break-all">Analiz: {report.analysis_id}</p>
      <div className="flex flex-wrap gap-4"><a className="underline underline-offset-4" href={report.dataset.source_url} target="_blank" rel="noreferrer">Yayıncı veri kaydı</a><a className="underline underline-offset-4" href={`/api/invoice-benchmark/report?version=${version}`} download={`synb2b-${version}-rapor.json`}>Raporu indir</a><Link className="underline underline-offset-4" to="/etiketli-faturalar?version=v2">Önceki ayrıntılı deney</Link></div>
    </div>
  </details>
}

export function InvoiceOverviewPage() {
  const { version, state } = useStudy()
  return <div className="flex min-w-0 flex-col gap-5">
    <PageHeader title="Fatura anomalileri" description="Etiketli işlem kayıtlarında neyi bulduk, neyi kaçırdık?">
      <Button asChild><Link to={`/synb2b-inceleme?version=${version}`}>İşlemleri incele</Link></Button>
    </PageHeader>
    <Loadable state={state} rows={5}>{(report) => {
      const m = totals(report)
      const p = m.tp / (m.tp + m.fp)
      const r = m.tp / (m.tp + m.fn)
      const lowPrecisionNetworks = (report.replications ?? []).filter((item) => (item.all_rows_metrics[report.selected_model].precision ?? 0) < .9).length
      const families = Object.entries(NAMES).map(([code, name]) => {
        const items = (report.replications ?? []).flatMap((item) => item.all_rows_topologies.filter((family) => family.code === code))
        return { name, tp: items.reduce((sum, item) => sum + item.tp, 0), positives: items.reduce((sum, item) => sum + item.positives, 0) }
      })
      return <>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted-foreground"><span>{formatInteger(m.rows)} sentetik işlem</span><span>{formatInteger(m.positives)} enjekte anomali</span><span>Model {version.toUpperCase()}</span></div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <StatTile label="Precision" value={pct(p)} hint="Alarmların ne kadarı doğru?" />
          <StatTile label="Recall" value={pct(r)} hint="Anomalilerin ne kadarını bulduk?" />
          <StatTile label="Bulunan / kaçırılan" value={`${formatInteger(m.tp)} / ${formatInteger(m.fn)}`} hint="Yayıncının enjekte ettiği anomaliler" />
          <StatTile label="Yanlış alarm" value={formatInteger(m.fp)} hint="Normal etiketli, alarm alan işlemler" />
        </div>
        <p className="rounded-lg border p-4 text-sm leading-relaxed">Önceki model aynı yeni kayıtlarda {pct(m.baselineTp / (m.baselineTp + m.baselineFp))} precision / {pct(m.baselineTp / (m.baselineTp + m.baselineFn))} recall verdi. Net {formatInteger(m.tp - m.baselineTp)} ek pozitif bulundu; yanlış alarm farkı {formatInteger(m.fp - m.baselineFp)}. {p >= .9 && r >= .9 ? 'Birleşik sentetik sonuçta her iki %90 hedefi sağlandı.' : 'Birlikte %90 precision / recall hedefi henüz sağlanmadı.'}</p>
        {lowPrecisionNetworks > 0 && <p className="text-sm text-muted-foreground">{lowPrecisionNetworks} / {report.replications?.length} ağda precision %90'ın altında. Ağ bazındaki oranlar aşağıdaki yöntem bölümünde açılabilir.</p>}
        <Section title="Hangi anomalileri buluyor?" description="Beş yeni ağın tüm kayıtları değerlendirilir; kaçırılan türler de gösterilir.">
          <div className="overflow-x-auto"><table className="w-full min-w-[32rem] text-left text-sm"><thead className="border-b text-xs text-muted-foreground"><tr><th className="py-2">Senaryo</th><th className="px-3 py-2">Bulunan</th><th className="px-3 py-2">Kaçırılan</th><th className="px-3 py-2">Recall</th></tr></thead><tbody className="divide-y">{families.map((item) => <tr key={item.name}><th scope="row" className="py-3 font-medium">{item.name}</th><td className="px-3 py-3">{formatInteger(item.tp)} / {formatInteger(item.positives)}</td><td className="px-3 py-3">{formatInteger(item.positives - item.tp)}</td><td className="px-3 py-3">{pct(item.tp / item.positives)}</td></tr>)}</tbody></table></div>
        </Section>
        <SourceNote />
        <StudyDetails report={report} version={version} />
      </>
    }}</Loadable>
  </div>
}

export function InvoiceExplorerPage() {
  const { version, state } = useStudy()
  return <div className="flex min-w-0 flex-col gap-5"><PageHeader title="İşlem inceleme" description="Yayıncı etiketiyle model kararını karşılaştırın; yanlış alarm ve kaçırmaları açın." /><Loadable state={state} rows={5}>{(report) => <>
    <p className="text-sm text-muted-foreground">{version === 'v3' ? 'Bu liste, dondurmadan sonra oluşturulan beş yeni değerlendirme ağının tüm kayıtlarını içerir.' : 'Bu V2 listesi, daha önce görülmüş orijinal son 20.000 kayıttır; ana sayfadaki 500.000 yeni kaydın listesi değildir.'}</p>
    <Section title="İşlemler"><CaseBrowser key={version} report={report} version={version} /></Section><SourceNote />
  </>}</Loadable></div>
}

export function InvoicePlaygroundPage() {
  return <div className="flex min-w-0 flex-col gap-5"><PageHeader title="Fatura denemesi" description="Fatura alanlarını değiştirip temel hesap ve mükerrerlik kontrollerini deneyin." /><Alert><AlertTitle>Öğretici kural denemesi</AlertTitle><AlertDescription>Bu form, SynB2B model ölçümünden ayrıdır. Girdi kaydedilmez; bu denemeden precision veya recall hesaplanmaz.</AlertDescription></Alert><InvoicePlayground /></div>
}
