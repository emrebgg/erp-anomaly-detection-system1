import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ExternalLink, FlaskConical, Search } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { InvoicePlayground } from '@/components/invoice-playground'
import { InvoiceExplanation } from '@/components/invoice-explanation'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { ApiError } from '@/lib/api'
import { formatInteger, formatPercent } from '@/lib/format'

const PAGE_SIZE = 20
const CONTROL_PAGE_SIZE = 10
type Metrics = { precision: number | null; recall: number | null; f1: number | null; average_precision: number | null; tp: number; fp: number; fn: number; tn: number; alarms: number; both_90_targets_met?: boolean; supplier_cluster_intervals95?: { precision: [number, number]; recall: [number, number] } }
export type Version = 'v1' | 'v2' | 'v3'
type Topology = { code: string; positives: number; tp: number; fn: number; recall: number | null }
type Replica = { seed: number; rows: number; positives: number; all_rows_metrics: Record<string, Metrics>; final_period_metrics: Record<string, Metrics>; all_rows_topologies: Topology[]; baseline_topologies: Topology[] }
export type Report = {
  analysis_id: string; version: string
  dataset: { name: string; source_url: string; license: string; synthetic: boolean }
  population: { rows: number; positives: number }
  splits: { name: string; records: number; positives: number; start: string | null; end: string | null }[]
  selected_model: string; selected_threshold: number | null; test_metrics: Metrics
  all_model_results: { name: string; feature_scope: string; metrics: Metrics; calibration_metrics: Metrics | null; threshold: number | null }[]
  topologies: Topology[]
  prior_test_seen?: boolean; independent_test?: boolean; parent_analysis_id?: string; replications?: Replica[]
  limitations: string[]
  controls: { records: number; positives: number; precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number; tn: number; decisions_correct: number; source_url: string; oracle_fields: boolean; limitations: string[]; prior_examples_seen?: boolean; baseline_metrics?: { fp: number; fn: number; decisions_correct: number } }
}
type Outcome = 'all' | 'tp' | 'fp' | 'fn' | 'tn'
type Finding = { code: string; title: string; meaning: string; evidence: unknown }
type ControlCase = { record_id: string; expected_decision: string; predicted_decision: string; findings: Finding[]; invoice: Record<string, unknown> }
type Controls = { items: ControlCase[]; total: number }
type Event = { transaction_id: string; invoice_id: string; datetime_utc: string; buyer_id: string; supplier_id: string; amount: number; payment_terms_days: number; label: number; topology: string | null; score: number | null; predicted: boolean; outcome: Outcome }
type CasesPage = { analysis_id: string; items: Event[]; total: number; page: number; page_size: number }
type Signal = { code: string; title: string; value: unknown; meaning: string }
type CaseDetail = { analysis_id: string; event: Event & Record<string, unknown>; features: Record<string, string | number | null>; signals: Signal[]; threshold: number | null; pair_reference?: Record<string, unknown> | null }

const FIELD_LABELS: Record<string, string> = {
  vendor: 'Satıcı', invoice_number: 'Fatura numarası', invoice_date: 'Fatura tarihi', due_date: 'Vade tarihi', po_number: 'Sipariş numarası', currency: 'Para birimi', subtotal: 'Ara toplam', discount: 'İskonto', tax: 'Vergi', total: 'Genel toplam',
  transaction_id: 'İşlem kimliği', invoice_id: 'Fatura kimliği', datetime_utc: 'İşlem zamanı · UTC', buyer_id: 'Alıcı kimliği', supplier_id: 'Satıcı kimliği', amount: 'Tutar', payment_terms_days: 'Ödeme vadesi · gün', supplier_category: 'Satıcı kategorisi', buyer_country: 'Alıcı ülkesi', label: 'Yayıncı etiketi', topology: 'Yayıncı senaryosu', score: 'Model skoru', predicted: 'Alarm kararı', outcome: 'Değerlendirme sonucu',
  network_seed: 'Değerlendirme ağı', source_transaction_id: 'Kaynak işlem kimliği', supplier_bank_account: 'Satıcı banka hesabı', age_days: 'Önceki işlemden geçen gün', relative_amount_gap: 'Göreli tutar farkı', causal_earlier: 'Referans daha eski', interpretation: 'Yorum', timestamp: 'Kaynak zaman damgası',
}
const TOPOLOGY_LABELS: Record<string, string> = {
  T1_vendor_injection: 'T1 · Yeni satıcı işlem patlaması', T2_invoice_cycling: 'T2 · Yakın tutarlı tekrar faturalar', T3_payment_term_manipulation: 'T3 · Ödeme vadesi değişikliği', T4_shell_supplier_ring: 'T4 · Ortak hesaplı satıcı ağı', T5_wire_redirection: 'T5 · Ödeme hesabı yönlendirmesi',
}
const DECISIONS: Record<string, string> = { auto_approve: 'Uygun', needs_review: 'İnceleme gerekli', reject: 'Reddet' }

function useVerifiedApi<T>(url: string) {
  const state = useApi<T>(url)
  return { ...state, data: state.error instanceof ApiError && state.error.status === 503 ? undefined : state.data }
}

function benchmarkUrl(path: string, version: Version) { return version === 'v1' ? path : `${path}${path.includes('?') ? '&' : '?'}version=${version}` }

function percent(value: number | null | undefined): string { return value === null || value === undefined ? '–' : formatPercent(value, 1) }
function number(value: number | null | undefined, digits = 4): string { return value === null || value === undefined ? '–' : value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) }
function valueText(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(valueText).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}
function metricRow(metric: Metrics) {
  return <><td className="px-3 py-2 tabular-nums">{percent(metric.precision)}</td><td className="px-3 py-2 tabular-nums">{percent(metric.recall)}</td><td className="px-3 py-2 tabular-nums">{percent(metric.f1)}</td><td className="px-3 py-2 tabular-nums">{number(metric.average_precision)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.tp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.fp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.fn)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.tn)}</td></>
}
function MetricsTable({ rows }: { rows: { name: string; metric: Metrics; threshold?: number | null; scope?: string }[] }) {
  return <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[44rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Model</th><th className="px-3 py-2">Precision</th><th className="px-3 py-2">Recall</th><th className="px-3 py-2">F1</th><th className="px-3 py-2">AP</th><th className="px-3 py-2">TP</th><th className="px-3 py-2">FP</th><th className="px-3 py-2">FN</th><th className="px-3 py-2">TN</th><th className="px-3 py-2">Eşik</th></tr></thead><tbody className="divide-y">{rows.map((row) => <tr key={row.name}><th scope="row" className="px-3 py-2 font-medium">{row.name}{row.scope && <span className="block text-xs font-normal text-muted-foreground">{row.scope}</span>}</th>{metricRow(row.metric)}<td className="px-3 py-2 tabular-nums">{number(row.threshold, 5)}</td></tr>)}</tbody></table></div>
}
function DataGrid({ values }: { values: Record<string, unknown> }) {
  return <dl className="grid gap-x-4 sm:grid-cols-2">{Object.entries(values).map(([key, value]) => <div key={key} className="min-w-0 border-b py-2 text-sm"><dt className="break-words text-xs text-muted-foreground">{FIELD_LABELS[key] ?? key.replaceAll('_', ' ')}</dt><dd className="break-words font-medium">{valueText(value)}</dd></div>)}</dl>
}
function InvoiceFields({ invoice }: { invoice: Record<string, unknown> }) {
  const fields = Object.fromEntries(Object.entries(invoice).filter(([key]) => key !== 'line_items'))
  const lines = Array.isArray(invoice.line_items) ? invoice.line_items as Record<string, unknown>[] : []
  return <div className="space-y-3"><DataGrid values={fields} />
    <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[32rem] text-left text-sm"><caption className="bg-muted/30 px-3 py-2 text-left font-medium">Fatura kalemleri</caption><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Ürün / hizmet</th><th className="px-3 py-2">Ürün kodu</th><th className="px-3 py-2">Miktar</th><th className="px-3 py-2">Birim fiyat</th><th className="px-3 py-2">Kalem tutarı</th></tr></thead><tbody className="divide-y">{lines.map((line, index) => <tr key={index}><td className="px-3 py-2">{valueText(line.description)}</td><td className="px-3 py-2">{valueText(line.sku)}</td><td className="px-3 py-2 tabular-nums">{valueText(line.quantity)}</td><td className="px-3 py-2 tabular-nums">{valueText(line.unit_price)}</td><td className="px-3 py-2 tabular-nums">{valueText(line.amount)}</td></tr>)}</tbody></table></div>
  </div>
}
function CaseDetailView({ id, version }: { id: string; version: Version }) {
  const state = useVerifiedApi<CaseDetail>(benchmarkUrl(`/api/invoice-benchmark/cases/${encodeURIComponent(id)}`, version))
  return <Loadable state={state} rows={4}>{(detail) => <div className="space-y-4">
    <Alert><AlertTitle>Yayıncı tarafından yerleştirilmiş sentetik etiket · {detail.event.label ? 'pozitif' : 'negatif'}</AlertTitle><AlertDescription>Model kararı: {detail.event.predicted ? 'alarm' : 'alarm yok'} · sonuç {detail.event.outcome.toUpperCase()} · skor {number(detail.event.score, 5)} · eşik {number(detail.threshold, 5)}. Özellik değerleri açıklayıcı bağlamdır; nedensel açıklama değildir.</AlertDescription></Alert>
    {version === 'v3' && <InvoiceExplanation key={id} id={id} analysisId={detail.analysis_id} />}
    <div><h4 className="mb-2 text-sm font-semibold">İşlem alanları</h4><DataGrid values={detail.event} /></div>
    {detail.pair_reference && <div className="rounded-lg border p-3"><h4 className="mb-2 text-sm font-semibold">Daha önceki benzer fatura · kaynak ilişkisi</h4><p className="mb-2 text-sm text-muted-foreground">Referans yalnız daha eski ve aynı alıcı/satıcı ilişkisindeki ham işlemdir. Benzerlik tek başına mükerrerlik veya hile kanıtı değildir.</p><DataGrid values={Object.fromEntries(Object.entries(detail.pair_reference).filter(([key]) => key !== 'timestamp' && key !== 'interpretation'))} /></div>}
    <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-semibold">Model girdileri</summary><div className="mt-3"><DataGrid values={detail.features} /></div></details>
    {detail.signals.length > 0 && <div><h4 className="mb-2 text-sm font-semibold">İnceleme sinyalleri</h4><ul className="space-y-2">{detail.signals.map((signal) => <li key={signal.code} className="rounded-lg border p-3"><p className="text-sm font-medium">{signal.title} <span className="text-muted-foreground">· {valueText(signal.value)}</span></p><p className="mt-1 text-sm text-muted-foreground">{signal.meaning}</p></li>)}</ul></div>}
  </div>}</Loadable>
}

function ControlsBrowser({ report, version }: { report: Report; version: Version }) {
  const [page, setPage] = useState(1)
  const [expanded, setExpanded] = useState<string | null>(null)
  const state = useVerifiedApi<Controls>(benchmarkUrl('/api/invoice-benchmark/controls', version))
  return <Loadable state={state} rows={6}>{(data) => {
    const items = data.items.slice((page - 1) * CONTROL_PAGE_SIZE, page * CONTROL_PAGE_SIZE)
    return <div className="space-y-3">
      <Alert><AlertTitle>50 sentetik örnek · temel iş kuralı uygunluğu</AlertTitle><AlertDescription>Yayıncının doğru yapılandırılmış fatura alanları (oracle JSON) doğrudan girdi olarak kullanılır; OCR ölçülmez. {report.controls.prior_examples_seen && 'V2 bu aynı 50 örnekteki hatalar görüldükten sonra geliştirildi. Bu oranlar bağımsız, yeni veri üzerindeki başarı değildir.'}</AlertDescription></Alert>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatTile label="Örnek" value={formatInteger(report.controls.records)} /><StatTile label="Anomali senaryosu" value={formatInteger(report.controls.positives)} /><StatTile label="Doğru karar" value={formatInteger(report.controls.decisions_correct)} hint={`${formatInteger(report.controls.decisions_correct)} / ${formatInteger(report.controls.records)} · üç karar sınıfı`} /><StatTile label="Precision / recall / F1" value={`${percent(report.controls.precision)} / ${percent(report.controls.recall)} / ${percent(report.controls.f1)}`} /></div>
      <p className="text-xs text-muted-foreground">TP {formatInteger(report.controls.tp)} · FP {formatInteger(report.controls.fp)} · FN {formatInteger(report.controls.fn)} · TN {formatInteger(report.controls.tn)}</p>
      {report.controls.baseline_metrics && <p className="rounded-lg bg-muted/40 p-3 text-sm">İlk sürüm → V2: yanlış alarm {report.controls.baseline_metrics.fp} → {report.controls.fp}; kaçırma {report.controls.baseline_metrics.fn} → {report.controls.fn}; doğru karar {report.controls.baseline_metrics.decisions_correct} → {report.controls.decisions_correct}. Satıcı kısaltmaları ve eksik sipariş kontrolü düzeltildi. Kalan kaçırma, PDF metin katmanı bulunmayan örnektir; yapılandırılmış alanlardan saptanamaz.</p>}
      <div className="space-y-2">{items.map((item) => <article key={item.record_id} className="rounded-lg border p-3">
        <button type="button" className="flex w-full flex-wrap items-center justify-between gap-2 rounded text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-expanded={expanded === item.record_id} onClick={() => setExpanded(expanded === item.record_id ? null : item.record_id)}>
          <span className="min-w-0"><strong className="break-all">{item.record_id}</strong><span className="block text-xs text-muted-foreground">Beklenen: {DECISIONS[item.expected_decision] ?? item.expected_decision} · kontrol: {DECISIONS[item.predicted_decision] ?? item.predicted_decision}</span></span><span className="text-xs text-muted-foreground">{item.findings.length ? `${item.findings.length} bulgu · ayrıntıyı ${expanded === item.record_id ? 'kapat' : 'aç'}` : `Bulgu yok · ayrıntıyı ${expanded === item.record_id ? 'kapat' : 'aç'}`}</span>
        </button>
        {expanded === item.record_id && <div className="mt-4 space-y-4 border-t pt-3"><div><h4 className="mb-2 text-sm font-semibold">Yapılandırılmış fatura alanları · oracle alanları: {report.controls.oracle_fields ? 'var' : 'yok'}</h4><InvoiceFields invoice={item.invoice} /></div><div><h4 className="mb-2 text-sm font-semibold">İş kuralı bulguları</h4>{item.findings.length ? <ul className="space-y-2">{item.findings.map((finding) => <li key={finding.code} className="rounded-lg bg-muted/40 p-3"><p className="text-sm font-medium">{finding.title} <span className="text-xs text-muted-foreground">({finding.code})</span></p><p className="mt-1 text-sm text-muted-foreground">{finding.meaning}</p><p className="mt-1 break-words text-xs">Kanıt: {valueText(finding.evidence)}</p></li>)}</ul> : <p className="text-sm text-muted-foreground">Bu örnekte kontrol bulgusu yok.</p>}</div></div>}
      </article>)}</div>
      {items.length === 0 && <p className="rounded-lg border p-4 text-sm text-muted-foreground">Gösterilecek örnek yok.</p>}
      <Pagination page={page} pageSize={CONTROL_PAGE_SIZE} total={data.total} onPage={(next) => { setPage(next); setExpanded(null) }} />
      <a className="inline-flex items-center gap-1 text-sm underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" href={report.controls.source_url} target="_blank" rel="noreferrer">Kaynak fixture ve beklenen alanlar <ExternalLink className="size-3.5" aria-hidden /></a>
      {report.controls.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{report.controls.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
    </div>
  }}</Loadable>
}

export function CaseBrowser({ report, version }: { report: Report; version: Version }) {
  const [outcome, setOutcome] = useState<Outcome>('all')
  const [topology, setTopology] = useState('all')
  const [queryDraft, setQueryDraft] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const params = new URLSearchParams({ outcome, q: query, page: String(page), page_size: String(PAGE_SIZE) })
  if (version !== 'v1') params.set('topology', topology)
  const state = useVerifiedApi<CasesPage>(benchmarkUrl(`/api/invoice-benchmark/cases?${params.toString()}`, version))
  return <div className="space-y-4">
    <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
      <label className="flex min-w-0 flex-1 flex-col gap-1 text-sm">İşlem ara<Input value={queryDraft} onChange={(event) => setQueryDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { setQuery(queryDraft.trim()); setPage(1); setSelected(null) } }} placeholder="İşlem, fatura veya taraf kimliği" /></label>
      <Button variant="outline" onClick={() => { setQuery(queryDraft.trim()); setPage(1); setSelected(null) }}><Search aria-hidden />Ara</Button>
      <label className="flex flex-col gap-1 text-sm">Sonuç<Select value={outcome} onValueChange={(value) => { setOutcome(value as Outcome); setPage(1); setSelected(null) }}><SelectTrigger aria-label="Model sonucu" className="w-full sm:w-56"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">Tüm kayıtlar</SelectItem><SelectItem value="tp">Doğru alarm · TP</SelectItem><SelectItem value="fp">Yanlış alarm · FP</SelectItem><SelectItem value="fn">Kaçırılan pozitif · FN</SelectItem><SelectItem value="tn">Doğru negatif · TN</SelectItem></SelectContent></Select></label>
      {version !== 'v1' && <label className="flex min-w-0 flex-col gap-1 text-sm">Yayıncı senaryosu<Select value={topology} onValueChange={(value) => { setTopology(value); setPage(1); setSelected(null) }}><SelectTrigger aria-label="Yayıncı senaryosu" className="w-full sm:w-72"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">Tüm senaryolar ve negatifler</SelectItem>{Object.entries(TOPOLOGY_LABELS).map(([code, label]) => <SelectItem key={code} value={code}>{label}</SelectItem>)}</SelectContent></Select></label>}
    </div>
    <Loadable state={state} rows={5}>{(result) => <>
      <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[44rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Zaman</th><th className="px-3 py-2">İşlem / fatura</th><th className="px-3 py-2">Alıcı → tedarikçi</th><th className="px-3 py-2">Tutar</th><th className="px-3 py-2">Etiket / sonuç</th><th className="px-3 py-2">Skor</th></tr></thead><tbody className="divide-y">{result.items.map((item) => <tr key={item.transaction_id} className={selected === item.transaction_id ? 'bg-muted/50' : 'hover:bg-muted/30'}><td className="px-3 py-2 tabular-nums">{item.datetime_utc}</td><th scope="row" className="px-3 py-2 font-medium"><button type="button" className="break-all text-left underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-pressed={selected === item.transaction_id} onClick={() => setSelected(selected === item.transaction_id ? null : item.transaction_id)}>{item.transaction_id}<span className="block font-normal text-muted-foreground">{item.invoice_id}</span></button></th><td className="px-3 py-2">{item.buyer_id}<span className="block text-muted-foreground">{item.supplier_id}</span></td><td className="px-3 py-2 tabular-nums">{number(item.amount, 2)}</td><td className="px-3 py-2">{item.label ? `Sentetik pozitif · ${item.topology ?? 'etiketsiz'}` : 'Sentetik negatif'}<span className="block font-medium">{item.outcome.toUpperCase()}</span></td><td className="px-3 py-2 tabular-nums">{number(item.score, 5)}</td></tr>)}</tbody></table>
        {result.items.length === 0 && <p className="p-4 text-sm text-muted-foreground">Bu filtrede kayıt yok.</p>}
      </div>
      <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(next) => { setPage(next); setSelected(null) }} />
      <p className="text-xs text-muted-foreground">Gösterilen skorlar model puanıdır; kalibre edilmiş hile olasılığı veya gerçek olayın doğrulanması değildir. Seçim: {report.selected_model} · eşik {number(report.selected_threshold, 5)}.</p>
      {selected && <div className="border-t pt-4"><h3 className="mb-3 text-sm font-semibold">İşlem ayrıntısı</h3><CaseDetailView id={selected} version={version} /></div>}
    </>}</Loadable>
  </div>
}

function ReplicationPanel({ report }: { report: Report }) {
  const replicas = report.replications ?? []
  if (!replicas.length) return null
  const totals = replicas.reduce((sum, item) => {
    const metric = item.all_rows_metrics[report.selected_model]
    return { rows: sum.rows + item.rows, positives: sum.positives + item.positives,
      tp: sum.tp + metric.tp, fp: sum.fp + metric.fp, fn: sum.fn + metric.fn,
      baselineTp: sum.baselineTp + item.all_rows_metrics.v1_frozen.tp,
      baselineFp: sum.baselineFp + item.all_rows_metrics.v1_frozen.fp,
      baselineFn: sum.baselineFn + item.all_rows_metrics.v1_frozen.fn }
  }, { rows: 0, positives: 0, tp: 0, fp: 0, fn: 0, baselineTp: 0, baselineFp: 0, baselineFn: 0 })
  const cyclingTotals = replicas.reduce((sum, item) => {
    const current = item.all_rows_topologies.find((value) => value.code === 'T2_invoice_cycling')
    const baseline = item.baseline_topologies.find((value) => value.code === 'T2_invoice_cycling')
    return { tp: sum.tp + (current?.tp ?? 0), positives: sum.positives + (current?.positives ?? 0), baselineTp: sum.baselineTp + (baseline?.tp ?? 0) }
  }, { tp: 0, positives: 0, baselineTp: 0 })
  return <Section title="Yeni sentetik ağlarda sabit model deneyi" description="Modeller ve eşikler dondurulduktan sonra oluşturulan beş ağ. Aynı yayıncı üreticisi kullanılır; gerçek şirket veya başka üreticiye aktarım ölçülmez.">
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatTile label="Yeni ağ / işlem" value={`${replicas.length} / ${formatInteger(totals.rows)}`} /><StatTile label="Enjekte pozitif etiket" value={formatInteger(totals.positives)} /><StatTile label="Tüm yeni kayıtlarda precision" value={percent(totals.tp / (totals.tp + totals.fp))} /><StatTile label="Tüm yeni kayıtlarda recall" value={percent(totals.tp / (totals.tp + totals.fn))} /></div>
    <p className="my-3 text-sm text-muted-foreground">TP {formatInteger(totals.tp)} · FP {formatInteger(totals.fp)} · FN {formatInteger(totals.fn)}. Her ağda geçmiş boş başlar; önceki etiketsiz işlemlerle güncellenir. Eğitim, eşik seçimi ve model değişimi yapılmaz. Tüm kayıtlar ve geçmiş biriktikten sonraki son %20 dönem ayrı gösterilir.</p>
    <p className="mb-3 rounded-lg bg-muted/40 p-3 text-sm">V1, aynı yeni kayıtlarda {percent(totals.baselineTp / (totals.baselineTp + totals.baselineFp))} precision / {percent(totals.baselineTp / (totals.baselineTp + totals.baselineFn))} recall verdi: {formatInteger(totals.baselineTp)} TP, {formatInteger(totals.baselineFp)} FP, {formatInteger(totals.baselineFn)} FN. Tespit kazancı ve yanlış alarm yükü birlikte değerlendirilmelidir.</p>
    <p className="mb-3 text-sm">Yakın tutarlı tekrarlar: V1 recall {percent(cyclingTotals.baselineTp / cyclingTotals.positives)} → V2 {percent(cyclingTotals.tp / cyclingTotals.positives)}; {formatInteger(cyclingTotals.tp)} / {formatInteger(cyclingTotals.positives)} pozitif bulundu, {formatInteger(cyclingTotals.positives - cyclingTotals.tp)} kaçırıldı.</p>
    <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[54rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Tohum</th><th className="px-3 py-2">İşlem</th><th className="px-3 py-2">Tüm kayıt · P / R</th><th className="px-3 py-2">Yakın tekrar · recall</th><th className="px-3 py-2">V1 yakın tekrar · recall</th><th className="px-3 py-2">Son %20 · P / R</th></tr></thead><tbody className="divide-y">{replicas.map((item) => {
      const metric = item.all_rows_metrics[report.selected_model]
      const tail = item.final_period_metrics[report.selected_model]
      const cycling = item.all_rows_topologies.find((value) => value.code === 'T2_invoice_cycling')
      const baseline = item.baseline_topologies.find((value) => value.code === 'T2_invoice_cycling')
      return <tr key={item.seed}><th scope="row" className="px-3 py-2 font-medium">{item.seed}</th><td className="px-3 py-2">{formatInteger(item.rows)}</td><td className="px-3 py-2">{percent(metric.precision)} / {percent(metric.recall)}</td><td className="px-3 py-2">{percent(cycling?.recall)}<span className="block text-xs text-muted-foreground">{cycling?.tp} / {cycling?.positives}</span></td><td className="px-3 py-2">{percent(baseline?.recall)}</td><td className="px-3 py-2">{percent(tail.precision)} / {percent(tail.recall)}</td></tr>
    })}</tbody></table></div>
    <p className="mt-3 text-xs text-muted-foreground">Son %20 döneminde geçmiş birikmiştir ve daha kolay vade/hesap değişikliği örnekleri daha yoğundur. Bu dilimin yüksek oranları, tüm 500.000 kaydın sonucunun yerine geçmez.</p>
  </Section>
}

export function LabeledInvoicesPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const version: Version = searchParams.get('version') === 'v2' ? 'v2' : 'v1'
  const rawReportState = useVerifiedApi<Report>(benchmarkUrl('/api/invoice-benchmark/report', version))
  const wrongVersion = rawReportState.data && rawReportState.data.version !== version
  const reportState = wrongVersion ? { ...rawReportState, data: undefined,
    error: new Error('Sunucu yanıtının sürümü seçilen deneyle uyuşmuyor. Sunucuyu yeniden başlatıp tekrar deneyin.') } : rawReportState
  return <div className="flex min-w-0 flex-col gap-5">
    <PageHeader title="Etiketli fatura deneyi" description="Fatura alanlarında canlı iş kuralı kontrolü ve ayrı etiketli deney sonuçları." />
    <Alert>
      <AlertTitle>Ana çalışma · hazır etiketli fatura/işlem verisi</AlertTitle>
      <AlertDescription>Odak, satıcı faturalarında tutar, vade, banka hesabı ve tekrar örüntüleridir. Orijinal 100.000 SynB2B işleminin etiketleri yayıncıdan gelir; 500.000 ek kaydın etiketleri aynı yayıncının sabit üreticisiyle oluşturulmuştur. Bu deney için kullanıcıdan uzman etiketi beklenmez. Veri sentetiktir; sipariş ve mal kabul dahil bütün satın alma zinciri veya gerçek şirket başarısı ölçülmez.</AlertDescription>
    </Alert>
    <nav aria-label="Fatura demosu bölümleri" className="flex flex-wrap gap-4 text-sm"><a className="underline underline-offset-4" href="#canli-fatura-kontrolu">Canlı fatura kontrolü</a><a className="underline underline-offset-4" href="#etiketli-sonuclar">Etiketli deney sonuçları</a>{version === 'v2' && <a className="underline underline-offset-4" href="#yeni-sentetik-aglar">500 bin yeni işlem</a>}</nav>
    <label className="flex flex-col gap-1 text-sm sm:max-w-md">Model deneyi sürümü<Select value={version} onValueChange={(value) => setSearchParams({ version: value })}><SelectTrigger aria-label="Model deneyi sürümü" className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="v1">V1 · Dondurulmuş temel deney</SelectItem><SelectItem value="v2">V2 · Fatura ilişkileri ve yeni sentetik ağlar</SelectItem></SelectContent></Select></label>
    <div id="canli-fatura-kontrolu" className="scroll-mt-20"><InvoicePlayground /></div>
    <div id="etiketli-sonuclar" className="scroll-mt-20">
    <Loadable state={reportState} rows={6}>{(report) => <>
      {report.prior_test_seen && <Alert className="border-amber-500/60 bg-amber-500/10"><AlertTitle>V2 geliştirme deneyi · önceki test görüldü</AlertTitle><AlertDescription>Son 20.000 kayıt V1 çalışmasında görüldü; bu dilimdeki V2 karşılaştırması yeni kör test değildir. Yeni oluşturulan ağların sonuçları ayrı bölümde, sabit modellerle raporlanır.</AlertDescription></Alert>}
      <Alert className="border-amber-500/60 bg-amber-500/10"><FlaskConical aria-hidden /><AlertTitle>Sentetik veri · yayımlayıcı tarafından yerleştirilmiş etiketler</AlertTitle><AlertDescription>SynB2B kayıtları bütünüyle sentetiktir; pozitif etiketler generator tarafından yerleştirilmiştir ve gerçek şirket hilesinin doğrulanması değildir. 50 faturalık bölüm yapılandırılmış alanlarda temel iş kuralı kontrolüdür. 100.000 işlem bölümü zaman sıralı model deneyidir; sonuçları gerçek dünyadaki tespit başarısı olarak yorumlamayın.</AlertDescription></Alert>

      <Section title="Temel iş kuralı uygunluğu · 50 sentetik örnek" description="Yapılandırılmış satıcı faturası, satın alma siparişi ve mal kabul uyumu. Aritmetik ve mükerrerlik kontrolleri gösterilir; satış siparişi / sevkiyat eşleştirmesi, OCR veya öğrenilmiş model testi değildir.">
        <ControlsBrowser report={report} version={version} />
      </Section>

      {report.replications?.length ? <div id="yeni-sentetik-aglar" className="scroll-mt-20"><ReplicationPanel report={report} /></div> : null}

      <Section title="Zaman sıralı anomali deneyi · SynB2B-Fraud" description={<span><a href={report.dataset.source_url} target="_blank" rel="noreferrer" className="underline underline-offset-4">{report.dataset.name} <ExternalLink className="inline size-3" aria-hidden /></a> · {report.dataset.license} · sentetik: {report.dataset.synthetic ? 'evet' : 'hayır'}</span>}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="İşlem" value={formatInteger(report.population.rows)} />
          <StatTile label="Yayımlayıcı pozitif etiketi" value={formatInteger(report.population.positives)} hint="Generator tarafından yerleştirilmiş" />
          <StatTile label="Seçilen model" value={report.selected_model} hint={`Eşik ${number(report.selected_threshold, 5)}`} />
          <StatTile label={version === 'v2' ? 'Görülmüş dönem · P / R / F1' : 'Test · P / R / F1'} value={`${percent(report.test_metrics.precision)} / ${percent(report.test_metrics.recall)} / ${percent(report.test_metrics.f1)}`} hint={`AP ${number(report.test_metrics.average_precision)} · alarmlar ${formatInteger(report.test_metrics.alarms)}`} />
        </div>
        <div className="mt-4 overflow-x-auto rounded-lg border"><table className="w-full min-w-[40rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Zaman bölümü</th><th className="px-3 py-2">Kayıt</th><th className="px-3 py-2">Pozitif etiket</th><th className="px-3 py-2">Başlangıç</th><th className="px-3 py-2">Bitiş</th></tr></thead><tbody className="divide-y">{report.splits.map((split) => <tr key={split.name}><th scope="row" className="px-3 py-2 font-medium">{split.name}</th><td className="px-3 py-2 tabular-nums">{formatInteger(split.records)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(split.positives)}</td><td className="px-3 py-2">{split.start ?? '–'}</td><td className="px-3 py-2">{split.end ?? '–'}</td></tr>)}</tbody></table></div>
        <div className="mt-4 rounded-lg border p-4"><h3 className="mb-2 text-sm font-semibold">{version === 'v2' ? 'Görülmüş dönem karşılaştırması' : 'Dondurulmuş test sonucu'} · {report.selected_model}</h3><p className="mb-3 text-sm text-muted-foreground">{version === 'v2' ? 'V2, V1 hataları görüldükten sonra geliştirildi. Bu 20.000 kayıttaki sonuç yeni bağımsız test değildir; aday ve eşik seçimi yine yalnız kalibrasyondadır.' : 'Model yalnız eğitim bölümünde öğrenildi. Model seçimi ve eşik kalibrasyon bölümünde sabitlenip test daha sonra puanlandı.'} Geçmiş özellikleri yalnız daha eski, etiketsiz işlemlerle güncellenir; model yeniden eğitilmez. Etiket, senaryo ve olay kimlikleri model girdisi değildir. Bu dilimde hem P hem R ≥ %90: <strong>{report.test_metrics.both_90_targets_met ? 'Evet' : 'Hayır'}</strong>.</p><MetricsTable rows={[{ name: report.selected_model, metric: report.test_metrics, threshold: report.selected_threshold }]} />{report.test_metrics.supplier_cluster_intervals95 && <p className="mt-3 text-xs text-muted-foreground">Satıcı kümeleriyle bootstrap %95 aralığı: precision {percent(report.test_metrics.supplier_cluster_intervals95.precision[0])}–{percent(report.test_metrics.supplier_cluster_intervals95.precision[1])}; recall {percent(report.test_metrics.supplier_cluster_intervals95.recall[0])}–{percent(report.test_metrics.supplier_cluster_intervals95.recall[1])}.{report.test_metrics.supplier_cluster_intervals95.recall[0] < .9 && ' Recall alt sınırı %90’ın altında.'} Bu aralık farklı şirketi, ortak alıcı etkisini veya model seçimi belirsizliğini kapsamaz.</p>}</div>
      </Section>

      <Section title="Diğer modeller" description="Aday karşılaştırması ve kalibrasyon sonuçları. Bu tablo seçilen modelin sabit test kararını değiştirmez.">
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Model karşılaştırmasını aç · {formatInteger(report.all_model_results.length)} model</summary><div className="mt-3"><MetricsTable rows={report.all_model_results.map((item) => ({ name: item.name, metric: item.metrics, threshold: item.threshold, scope: item.feature_scope }))} /></div><div className="mt-3 overflow-x-auto rounded-lg border"><table className="w-full min-w-[28rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Model</th><th className="px-3 py-2">Kalibrasyon P</th><th className="px-3 py-2">Kalibrasyon R</th><th className="px-3 py-2">Kalibrasyon F1</th></tr></thead><tbody className="divide-y">{report.all_model_results.map((item) => <tr key={item.name}><th scope="row" className="px-3 py-2 font-medium">{item.name}</th><td className="px-3 py-2">{percent(item.calibration_metrics?.precision)}</td><td className="px-3 py-2">{percent(item.calibration_metrics?.recall)}</td><td className="px-3 py-2">{percent(item.calibration_metrics?.f1)}</td></tr>)}</tbody></table></div></details>
      </Section>

      <Section title="Topoloji bazında test recall" description="Her senaryoda kaç sentetik pozitif alarm aldı ve kaçı kaçırıldı. Topoloji etiketleri yalnız raporlama içindir.">
        <p className="mb-3 rounded-lg border border-amber-500/50 bg-amber-500/10 p-3 text-sm">{version === 'v2' ? 'Bu tablo daha önce görülmüş son dönem dilimidir. Yeni ağlardaki sonuçlarla birlikte değerlendirin.' : 'Yakın tutarlı tekrar faturalar hâlâ zayıf alan.'} Bu dönemde kolay tespit edilen vade ve hesap değişikliği örnekleri daha yoğun; yüksek genel recall her senaryoda aynı başarı anlamına gelmez.</p>
        <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[32rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Topoloji</th><th className="px-3 py-2">Pozitif</th><th className="px-3 py-2">TP</th><th className="px-3 py-2">FN</th><th className="px-3 py-2">Recall</th></tr></thead><tbody className="divide-y">{report.topologies.map((item) => <tr key={item.code}><th scope="row" className="px-3 py-2 font-medium">{TOPOLOGY_LABELS[item.code] ?? item.code}</th><td className="px-3 py-2 tabular-nums">{formatInteger(item.positives)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.tp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.fn)}</td><td className="px-3 py-2 tabular-nums">{percent(item.recall)}</td></tr>)}</tbody></table></div>
      </Section>

      {report.limitations.length > 0 && <Section title="Yorumlama sınırları"><ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{report.limitations.map((item) => <li key={item}>{item}</li>)}</ul></Section>}

      <Section title="SynB2B işlem inceleyici" description="Yayımlayıcı sentetik etiketi, model kararı, skor ve temel iş alanlarını birlikte inceleyin."><CaseBrowser key={version} report={report} version={version} /></Section>
      <p className="break-all text-xs text-muted-foreground">Analiz {report.analysis_id} · sürüm {report.version} · kaynak lisansı {report.dataset.license}. Rapor, model skorlarını olasılık ya da doğrulanmış hile kanıtı olarak sunmaz.</p>
    </>}</Loadable>
    </div>
  </div>
}
