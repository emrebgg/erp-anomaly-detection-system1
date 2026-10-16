import { Download, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { PageHeader } from '@/components/layout/app-shell'
import { ErrorBlock, Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { formatDateTime, formatInteger, formatNumber, formatScore } from '@/lib/format'

type Channel = 'all' | 'statistical' | 'structural' | 'product_context' | 'price_context' | 'data_quality' | 'company_context'
interface PriceContextExperiment {
  primary_model: string; primary_budget: number; selection: string
  models: { name: string; title: string; primary: boolean; policy: Record<string, unknown>; coverage: { partition: string; rows: number; supported_lines: number; coverage: number }[]; operating_points: { budget: number; calibration_supported_invoices: number; calibration_new_alerts: number; test_supported_invoices: number; test_price_alerts: number; test_new_candidates: number; subtle_price_new_hits: number; subtle_price_cases: number }[] }[]
  paired_price_changes: { factor: number; cases: number; models: { name: string; detected: number; newly_detected: number; baseline_price_alerts: number }[] }[]
  limitations: string[]
}
interface Report {
  analysis_id: string
  dataset: { name: string; source_url: string; license: string; description: string; currency: string; attribution: string }
  population: { rows: number; invoices: number; products: number; customers: number; cancellation_invoices: number }
  partitions: { name: string; invoices: number; rows: number; start: string; end: string; candidates: number; product_context_supported_lines?: number; product_context_coverage?: number }[]
  candidate_count: number
  total_candidate_count: number
  policy: Record<string, unknown>
  source?: { verified?: boolean }
  findings_summary: { code: string; title: string; invoices: number }[]
  real_precision: null
  real_recall: null
  system2_used: false
  source_integrity_verified: boolean
  limitations: string[]
  version?: string; parent_analysis_id?: string; evaluation_kind?: string; prior_test_seen?: boolean; independent_test?: boolean
  delta?: { base_candidates: number; additional_candidates: number; removed_candidates: number }
  price_context_experiment?: PriceContextExperiment
}
interface Candidate {
  invoice_id: string; invoice_date: string; customer_id: string; country: string; is_cancellation: boolean
  line_count: number; total_gbp: number; score: number; flagged: boolean; channels: string[]
  findings: { code: string; title: string; meaning: string; severity: string }[]; partition: string
}
interface Page { items: Candidate[]; total: number; page: number; page_size: number }
interface Evidence {
  invoice_id: string; document: Record<string, unknown>; channels: string[]
  findings: { code: string; title: string; meaning: string; severity: string }[]
  lines: Record<string, unknown>[]; line_total: number; line_limit: number
  focus_row_ids: string[]; focused_line_count: number
  company_context?: { definition: string; time_scope: string; matched_source_rows: number; potential_offset_pairs: number; ambiguous_source_rows: number; matches_returned: number; truncated: boolean; interpretation: string; source_rows_examined: number; eligible_source_rows: number; source_rows_truncated: boolean; as_of: string | null; partial_returns_not_matched: string; matches: Record<string, unknown>[] }
  real_precision: null; real_recall: null; fraud_confirmed: false; legal_violation_confirmed: false
}
interface ControlledReport {
  changed_invoices: number; control_invoices: number; detected_changes: number; alerted_controls: number
  recall_on_injected_changes: number | null; control_alert_rate: number | null
  scenarios: { code: string; title: string; changed: number; detected: number; detection_rate: number | null; baseline_alerts: number; newly_flagged: number }[]
  examples: { synthetic_invoice_id: string; source_invoice_id: string; scenario: string; expected_finding: string; before: Record<string, string>; after: Record<string, string>; detected: boolean; findings: { code: string; title: string }[] }[]
  limitations: string[]
}
interface ReviewSample { analysis_id: string; total: number; items: { invoice_id: string }[] }
interface ReviewEvidence { analysis_id: string; invoice_id: string; header: Record<string, unknown>; lines: Record<string, unknown>[]; line_total: number }
const PAGE_SIZE = 25
const withVersion = (path: string, version: string) => `${path}${path.includes('?') ? '&' : '?'}version=${version}`
const CHANNELS: { key: Channel; name: string }[] = [
  { key: 'all', name: 'Tüm sinyaller' }, { key: 'statistical', name: 'İstatistiksel' },
  { key: 'structural', name: 'Yapısal' }, { key: 'product_context', name: 'Ürün geçmişi' },
  { key: 'price_context', name: 'Fiyat bağlamı' },
  { key: 'company_context', name: 'Şirket bağlamı' }, { key: 'data_quality', name: 'Veri kalitesi' },
]
function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (typeof value === 'number') return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 4 }).format(value)
  return String(value)
}
function FieldGrid({ values }: { values: Record<string, unknown> }) {
  const labels: Record<string, string> = {
    invoice_id: 'Fatura numarası', invoice_date: 'Fatura tarihi', customer_id: 'Müşteri numarası', country: 'Ülke',
    is_cancellation: 'İptal işareti', document_kind: 'Belge türü', line_count: 'Satır sayısı', total_gbp: 'Kalemlerden hesaplanan toplam (GBP)',
    score: 'Sıralama skoru', flagged: 'İnceleme kuyruğunda', channels: 'Sinyal kanalları', raw_if_score: 'Ham istatistiksel skor',
    is_focused: 'Bulgu ile ilişkili',
    price_supported: 'Yeterli ürün fiyat geçmişi var', price_nonconformity: 'Aralık dışı log fiyat uzaklığı',
    context_price: 'Fiyat bağlam referansı (GBP)', price_lower: 'Alt fiyat sınırı (GBP)',
    price_upper: 'Üst fiyat sınırı (GBP)', price_support_invoices: 'Eğitimde destekleyen fatura',
    price_context_level: 'Fiyat bağlam modeli', price_reference_method: 'Referans yöntemi',
    price_context_invoices: 'Bağlamı destekleyen farklı fatura', price_context_threshold: 'Kalibrasyon eşiği (log uzaklık)',
    price_context_flag: 'Yeni fiyat bağlamı sinyali', price_context_count: 'Fiyat bağlamı sinyalli satır',
    price_nonconformity_max: 'En yüksek fiyat bağlamı uzaklığı (log)',
    price_ratio_max: 'Geçmişe göre en yüksek fiyat oranı', quantity_ratio_max: 'Geçmişe göre en yüksek miktar oranı',
    structural_count: 'Yapısal sinyal sayısı', repeated_line_count: 'Tekrarlanan satır sayısı', row_id: 'Kaynak satır kimliği',
    stock_code: 'Ürün kodu', description: 'Ürün açıklaması', quantity: 'Miktar', unit_price: 'Birim fiyat (GBP)',
    source_sheet: 'Kaynak sayfa', source_row: 'Kaynak satır', unit_price_reference: 'Eğitim geçmişi referans fiyatı (GBP)',
    price_history_count: 'Fiyat geçmişi satır sayısı', price_ratio: 'Fiyat / referans oranı',
    quantity_reference: 'Eğitim geçmişi referans miktarı', quantity_upper_bound: 'Eğitim 99,5. yüzdelik miktar sınırı',
    quantity_ratio: 'Miktar / referans oranı', partition: 'Zaman bölümü',
    global_quantity_extreme_count: 'Şirket genelindeki uç miktar satırı', global_line_value_extreme_count: 'Şirket genelindeki uç satır değeri',
    context_unsupported_extreme_count: 'Ürün geçmişi yetersiz uç satır',
  }
  return <dl className="grid gap-x-5 sm:grid-cols-2">{Object.entries(values).map(([key, value]) => <div key={key} className="min-w-0 border-b py-2 text-sm"><dt className="text-xs text-muted-foreground">{labels[key] ?? key.replaceAll('_', ' ')}</dt><dd className="break-words font-medium">{display(value)}</dd></div>)}</dl>
}
function PriceContextComparison({ experiment }: { experiment?: PriceContextExperiment }) {
  if (!experiment) return null
  const primaryModel = experiment.models.find((model) => model.name === experiment.primary_model)
  const primaryPoint = primaryModel?.operating_points.find((point) => Math.abs(point.budget - experiment.primary_budget) < 1e-9)
  return <Section title="Fiyat bağlamı modelleri · geliştirme karşılaştırması" description="Etiketsiz aynı satış dönemlerinde karşılaştırma. Gerçek fraud ölçümü değildir; model/bütçe seçimi test sonuçlarına göre yapılmamıştır.">
    <div className="flex flex-col gap-4">
      <Alert><AlertTitle>Gerçek hile precision/recall bilinmiyor</AlertTitle><AlertDescription>Destek kapsamı ve önceden belirlenen örnek vakalar gösterilir; bunlar gerçek fraud etiketi değildir. Birincil karşılaştırma kalibrasyonda önceden belirlenen {formatNumber(experiment.primary_budget * 100)}% fiyat uyarı bütçesidir. Diğer bütçeler duyarlılık görünümüdür.</AlertDescription></Alert>
      <p className="text-xs text-muted-foreground">Birincil yöntem ve %1 bütçe son dönem skorlamasından önce sabitlendi. {experiment.primary_model === 'supported_levels' ? '“Destekli fiyat seviyeleri” yöntemi tek referans fiyatı üretir; alt/üst değerler aynı noktadır, tahmin aralığı değildir.' : ''}</p>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-2">Model / çalışma noktası</th><th className="p-2">Kalibrasyon: yeni uyarı</th><th className="p-2">Test: yeni aday</th><th className="p-2">İnce fiyat vakası: yakalandı</th><th className="p-2">Desteklenen test faturası</th></tr></thead><tbody>{experiment.models.flatMap((model) => model.operating_points.map((point) => {
        const primary = model.name === experiment.primary_model && Math.abs(point.budget - experiment.primary_budget) < 1e-9
        return <tr key={`${model.name}-${point.budget}`} className={`border-b ${primary ? 'bg-muted/50 font-medium' : ''}`}><td className="p-2">{model.title}{primary ? ' · birincil' : ` · ${formatNumber(point.budget * 100)}%`}</td><td className="p-2">{formatInteger(point.calibration_new_alerts)} / {formatInteger(point.calibration_supported_invoices)} destekli fatura</td><td className="p-2">{formatInteger(point.test_new_candidates)} · {formatInteger(point.test_price_alerts)} fiyat uyarısı</td><td className="p-2">{formatInteger(point.subtle_price_new_hits)} / {formatInteger(point.subtle_price_cases)}</td><td className="p-2">{formatInteger(point.test_supported_invoices)}</td></tr>
      }))}</tbody></table></div>
      {primaryPoint && <p className="text-xs text-muted-foreground">Birincil model: {primaryModel?.title} · fiyat uyarısı {formatInteger(primaryPoint.test_price_alerts)} · toplam yeni aday {formatInteger(primaryPoint.test_new_candidates)}. Ürün fiyat geçmişi kapsamı, kalite garantisi değildir.</p>}
      <details className="rounded-lg border px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Ürün fiyat geçmişi kapsamı</summary><div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-2">Model</th><th className="p-2">Bölüm</th><th className="p-2">Desteklenen satır</th><th className="p-2">Toplam satır</th><th className="p-2">Kapsam</th></tr></thead><tbody>{experiment.models.flatMap((model) => model.coverage.map((item) => <tr key={`${model.name}-${item.partition}`} className="border-b"><td className="p-2">{model.title}</td><td className="p-2">{item.partition}</td><td className="p-2">{formatInteger(item.supported_lines)}</td><td className="p-2">{formatInteger(item.rows)}</td><td className="p-2">{formatNumber(item.coverage * 100)}%</td></tr>))}</tbody></table></div></details>
      {!!experiment.paired_price_changes.length && <details className="rounded-lg border px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Kontrollü fiyat değişimi alt kümesi</summary><div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-2">Önceden tanımlı değişim</th><th className="p-2">Vaka</th><th className="p-2">Model</th><th className="p-2">Bulunan</th><th className="p-2">Yeni yakalama</th><th className="p-2">Temel fiyat uyarısı</th></tr></thead><tbody>{experiment.paired_price_changes.flatMap((factor) => factor.models.map((model) => <tr key={`${factor.factor}-${model.name}`} className="border-b"><td className="p-2">{formatNumber(factor.factor)}× kaynak fiyat</td><td className="p-2">{formatInteger(factor.cases)}</td><td className="p-2">{model.name}</td><td className="p-2">{formatInteger(model.detected)}</td><td className="p-2">{formatInteger(model.newly_detected)}</td><td className="p-2">{formatInteger(model.baseline_price_alerts)}</td></tr>))}</tbody></table></div></details>}
      {experiment.limitations.length > 0 && <details className="rounded-lg border px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Fiyat deneyinin sınırları</summary><ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-muted-foreground">{experiment.limitations.map((item) => <li key={item}>{item}</li>)}</ul></details>}
    </div>
  </Section>
}
function EvidencePanel({ invoiceId, version }: { invoiceId: string | null; version: string }) {
  const evidence = useApi<Evidence>(invoiceId ? withVersion(`/api/sales-invoices/documents/${encodeURIComponent(invoiceId)}/evidence`, version) : null)
  const [expandedInvoice, setExpandedInvoice] = useState<string | null>(null)
  const showMore = expandedInvoice === invoiceId
  if (!invoiceId) return <p className="text-sm text-muted-foreground">Satır kanıtını görüntülemek için bir fatura seçin.</p>
  if (evidence.error) return <ErrorBlock error={evidence.error} onRetry={evidence.reload} />
  return <Loadable state={evidence} rows={5}>{(data) => <div className="flex flex-col gap-4">
    <Alert><AlertTitle>Gerçek satış kaydı · doğrulanmış hile etiketi yok</AlertTitle><AlertDescription>Skor olasılık değildir. İptal ve iadeler kendi iş akışlarıdır; hile veya hukuki ihlal doğrulanmış değildir. Gerçek precision/recall bilinmiyor.</AlertDescription></Alert>
    <Section title="Fatura özeti"><FieldGrid values={{ invoice_id: data.invoice_id, ...data.document }} /></Section>
    {data.findings.length > 0 && <Section title="İnceleme bulguları"><ul className="flex flex-col gap-2">{data.findings.map((finding) => <li key={finding.code} className="rounded-lg border p-3"><h3 className="font-medium">{finding.title}</h3><p className="text-sm text-muted-foreground">{finding.meaning}</p></li>)}</ul></Section>}
    {data.company_context && <Section title="Şirket içi olası karşı kayıtlar" description={`${data.company_context.definition}. ${data.company_context.time_scope}. Bulunan eşleşmeler yalnızca aday ilişkidir; iade/iptal/çözüm kanıtı değildir.`}><p className="mb-3 text-sm text-muted-foreground">{formatInteger(data.company_context.potential_offset_pairs)} olası çift · {formatInteger(data.company_context.ambiguous_source_rows)} belirsiz kaynak satırı · {data.company_context.truncated ? 'eşleşme gösterimi sınırlandırıldı' : 'eşleşmelerin tamamı gösteriliyor'} · {formatInteger(data.company_context.source_rows_examined)}/{formatInteger(data.company_context.eligible_source_rows)} uygun satır incelendi · kesim tarihi {data.company_context.as_of ? formatDateTime(data.company_context.as_of) : '–'}</p><p className="mb-3 text-xs text-muted-foreground">{data.company_context.partial_returns_not_matched} {data.company_context.source_rows_truncated ? 'Satır inceleme sınırı nedeniyle eşleşme bulunmaması yokluk kanıtı değildir.' : ''}</p><div className="flex flex-col gap-2">{data.company_context.matches.map((match, index) => <div key={String(match.source_row_id) + index} className="rounded-lg border p-3 text-sm"><strong>{String(match.source_invoice_id)} / {String(match.source_row_id)}</strong> ↔ <strong>{String(match.counterpart_invoice_id)} / {String(match.counterpart_row_id)}</strong><p className="text-muted-foreground">{String(match.source_invoice_date)} ({String(match.source_quantity)}) · {String(match.counterpart_invoice_date)} ({String(match.counterpart_quantity)}) · {display(match.minutes_apart)} dakika · {display(match.unit_price_gbp)} GBP</p></div>)}</div></Section>}
    <Section title={`Ürün satırları · ${formatInteger(data.line_total)} toplam`} description={`${data.focused_line_count ? `${formatInteger(data.focused_line_count)} bulguyla ilişkili satır öne alındı; ` : ''}${data.line_total > data.lines.length ? `İlk ${formatInteger(data.line_limit)} satır gösteriliyor. ` : ''}Gösterim sırası kaynak sırası olmayabilir; CSV tüm satırları kaynak sırasıyla içerir.`}>
      <div className="mb-3"><a className="inline-flex items-center gap-1 text-sm underline underline-offset-4" href={withVersion(`/api/sales-invoices/documents/${encodeURIComponent(invoiceId)}/lines.csv`, version)} download><Download className="size-3.5" /> Satır CSV'sini indir</a></div>
      <div className="flex flex-col gap-3">{data.lines.slice(0, showMore ? data.line_limit : 10).map((line, i) => <div key={`${display(line.row_id)}-${i}`} className={`rounded-lg border p-3 ${line.is_focused === true ? 'border-primary bg-primary/5' : ''}`}>{line.is_focused === true && <p className="mb-2 text-xs font-semibold text-primary">Bulguyla ilişkili kaynak satırı</p>}<FieldGrid values={line} /></div>)}</div>
      {data.lines.length > 10 && <Button variant="outline" onClick={() => setExpandedInvoice(showMore ? null : invoiceId)}>{showMore ? 'Daha az satır göster' : `İlk 10 satır gösteriliyor · ${formatInteger(data.lines.length - 10)} satırı daha aç`}</Button>}
    </Section>
  </div>}</Loadable>
}
function ControlledPanel({ version }: { version: string }) {
  const state = useApi<ControlledReport>(withVersion('/api/sales-invoices/controlled-report', version))
  return <Section title="Kontrollü değişiklik deneyi" description="Enjekte edilen değişiklikler gerçek satış kuyruğundan ayrı ölçülür. Bu oranlar gerçek fraud recall/precision değildir.">
    {state.error ? <ErrorBlock error={state.error} onRetry={state.reload} /> : <Loadable state={state} rows={3}>{(data) => <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><StatTile label="Enjekte edilen değişiklik" value={formatInteger(data.changed_invoices)} /><StatTile label="Amaçlanan bulgu üreten değişiklik" value={formatInteger(data.detected_changes)} /><StatTile label="Değiştirilmemiş kontrol faturası" value={formatInteger(data.control_invoices)} /><StatTile label="Önceden uyarı alan kontrol" value={formatInteger(data.alerted_controls)} /></div>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-2">Senaryo</th><th className="p-2">Değişen</th><th className="p-2">Amaçlanan bulgu yakalandı</th><th className="p-2">Kontrollü yakalama oranı</th><th className="p-2">Önceden uyarı</th><th className="p-2">Yeni uyarı</th></tr></thead><tbody>{data.scenarios.map((scenario) => <tr key={scenario.code} className="border-b"><td className="p-2">{scenario.title}</td><td className="p-2">{formatInteger(scenario.changed)}</td><td className="p-2">{formatInteger(scenario.detected)}</td><td className="p-2">{scenario.detection_rate === null ? '–' : `${formatNumber(scenario.detection_rate * 100)}%`}</td><td className="p-2">{formatInteger(scenario.baseline_alerts)}</td><td className="p-2">{formatInteger(scenario.newly_flagged)}</td></tr>)}</tbody></table></div>
      {!!data.examples?.length && <Section title="Değişiklik öncesi ve sonrası örnekler" description="Örnekler kontrollü senaryo kayıtlarıdır; gerçek şirket faturası veya fraud doğrulaması değildir."><div className="flex flex-col gap-2">{data.examples.map((item, index) => <details key={`${item.synthetic_invoice_id}-${index}`} className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">{item.scenario} · {item.detected ? 'amaçlanan bulgu bulundu' : 'amaçlanan bulgu bulunmadı'} · {item.source_invoice_id} → {item.synthetic_invoice_id}</summary><div className="mt-3 grid gap-3 md:grid-cols-2"><div><h4 className="text-xs font-semibold">Önce</h4><FieldGrid values={item.before} /></div><div><h4 className="text-xs font-semibold">Sonra</h4><FieldGrid values={item.after} /></div></div></details>)}</div></Section>}
      {data.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((x) => <li key={x}>{x}</li>)}</ul>}
    </div>}</Loadable>}
  </Section>
}
function BlindReviewPanel({ version }: { version: string }) {
  const sample = useApi<ReviewSample>(withVersion('/api/sales-invoices/review-sample', version))
  const [selected, setSelected] = useState('')
  const evidence = useApi<ReviewEvidence>(selected ? withVersion(`/api/sales-invoices/review-sample/${encodeURIComponent(selected)}/evidence`, version) : null)
  return <Section title="Kör uzman örneklemi" description="Örneklemdeki gerçek faturaların kaynak alanları ve puansız inceleme formu.">
    <div className="flex flex-col gap-4">
      <Alert><AlertTitle>Puan ve örneklem tabakası gizlenir</AlertTitle><AlertDescription>Bu bölüm kaynak kanıtını skor, sinyal ve adaylık bilgisi olmadan sunar. Uygulamanın diğer bölümlerinde kuyruk görünür; tam kör çalışma için bu dosyaları ayrı bir inceleme oturumunda açın. Henüz uzman etiketi veya ölçüm yoktur.</AlertDescription></Alert>
      {sample.error ? <ErrorBlock error={sample.error} onRetry={sample.reload} /> : <Loadable state={sample} rows={3}>{(data) => <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-3"><span className="text-sm text-muted-foreground">{formatInteger(data.total)} fatura · analiz <code className="break-all">{data.analysis_id}</code></span><Select value={selected} onValueChange={setSelected}><SelectTrigger size="sm" className="min-w-64" aria-label="Kör inceleme faturası"><SelectValue placeholder="Fatura seçin" /></SelectTrigger><SelectContent>{data.items.map((item) => <SelectItem key={item.invoice_id} value={item.invoice_id}>Fatura {item.invoice_id}</SelectItem>)}</SelectContent></Select><a className="inline-flex items-center gap-1 text-sm underline underline-offset-4" href={withVersion("/api/sales-invoices/review-template.csv", version)} download><Download className="size-3.5" /> Boş etiket şablonunu indir</a></div>
        {selected && (evidence.error ? <ErrorBlock error={evidence.error} onRetry={evidence.reload} /> : <Loadable state={evidence} rows={4}>{(packet) => <div className="flex flex-col gap-4"><Section title={`Puan içermeyen kaynak kanıtı · ${packet.invoice_id}`}><FieldGrid values={packet.header} /></Section><Section title={`Kaynak fatura satırları · ${formatInteger(packet.line_total)} toplam`}><div className="flex flex-col gap-3">{packet.lines.map((line, index) => <div className="rounded-lg border p-3" key={`${display(line.row_id)}-${index}`}><FieldGrid values={line} /></div>)}</div></Section></div>}</Loadable>)}
      </div>}</Loadable>}
    </div>
  </Section>
}
export function SalesInvoicesPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedVersion = searchParams.get('version')
  const version = requestedVersion === 'v1' || requestedVersion === 'v3' ? requestedVersion : 'v2'
  const meta = useApi<Report>(withVersion('/api/sales-invoices/report', version))
  const [partition, setPartition] = useState('test')
  const [channel, setChannel] = useState<Channel>('all')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const [lookup, setLookup] = useState('')
  useEffect(() => { const timer = setTimeout(() => { setQuery(search); setPage(1); setSelected(null) }, 300); return () => clearTimeout(timer) }, [search])
  const params = new URLSearchParams({ version, partition, channel, q: query, page: String(page), page_size: String(PAGE_SIZE) })
  const candidates = useApi<Page>(`/api/sales-invoices/candidates?${params}`)
  if (meta.error) return <main className="mx-auto w-full max-w-2xl"><ErrorBlock error={meta.error} onRetry={meta.reload} /></main>
  return <div className="flex flex-col gap-5">
    <PageHeader title="Satış faturaları" description="Gerçek çevrimiçi perakende fatura satırlarında etiketlenmemiş inceleme sinyalleri. SAP ERP, vergi faturası görüntüsü veya doğrulanmış fraud veri kümesi değildir." />
    <div className="flex justify-end"><Select value={version} onValueChange={(value) => { setSearchParams({ version: value }); setSelected(null); setPage(1) }}><SelectTrigger size="sm" aria-label="Satış analizi sürümü"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="v3">V3 · koşullu fiyat</SelectItem><SelectItem value="v2">V2 · şirket bağlamı</SelectItem><SelectItem value="v1">V1 · temel</SelectItem></SelectContent></Select></div>
    {version === 'v2' && <Alert><AlertTitle>V2 geliştirme sürümü · aynı test dönemi önceden görüldü</AlertTitle><AlertDescription>Bu sürüm V1 test verisini yeniden kullanır; bağımsız test değildir. {meta.data?.evaluation_kind ?? 'Geliştirme karşılaştırması'} · V1'e göre {formatInteger(meta.data?.delta?.additional_candidates ?? 0)} ek ve {formatInteger(meta.data?.delta?.removed_candidates ?? 0)} çıkarılan test adayı · gerçek fraud precision/recall bilinmiyor.</AlertDescription></Alert>}
    {version === 'v3' && <Alert><AlertTitle>V3 deneysel karşılaştırma · iki kat fiyat açığı kapanmadı</AlertTitle><AlertDescription>Birincil %1 ek inceleme bütçesinde eski iki kat fiyat ailesi 0/80 kaldı. V2 varsayılan sürümdür; V3, {formatInteger(meta.data?.delta?.additional_candidates ?? 0)} ek doğrulanmamış adayla araştırma görünümüdür. Aynı son dönem yeniden kullanıldı; bağımsız test veya gerçek precision/recall ölçümü değildir.</AlertDescription></Alert>}
    <Alert><AlertTitle>Gerçek hile etiketleri yok</AlertTitle><AlertDescription>Kaynak, bir UK çevrimiçi perakendecisinin iki yıllık işlem satırlarıdır. Gerçek hile precision/recall bilinmiyor. Skorlar olasılık değildir; C ile başlayan faturalar iptal olarak işaretlenmiştir ve hile etiketi sayılmaz.</AlertDescription></Alert>
    <Loadable state={meta} rows={4}>{(data) => <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"><StatTile label="İşlem satırı" value={formatInteger(data.population.rows)} /><StatTile label="Fatura/iptal belgesi" value={formatInteger(data.population.invoices)} /><StatTile label="Ürün" value={formatInteger(data.population.products)} /><StatTile label="Müşteri" value={formatInteger(data.population.customers)} /><StatTile label="İptal faturası" value={formatInteger(data.population.cancellation_invoices)} /></div>
      <Section title={data.dataset.name} description={data.dataset.description}><div className="flex min-w-0 flex-wrap gap-x-5 gap-y-2 text-sm"><span>Lisans: {data.dataset.license}</span><span>Para birimi: GBP</span><span>Kaynak bütünlüğü: {data.source_integrity_verified ? 'doğrulandı' : 'doğrulanmadı'}</span><span className="min-w-0">Analiz: <code className="break-all">{data.analysis_id}</code></span><a className="inline-flex items-center gap-1 underline underline-offset-4" href={data.dataset.source_url} target="_blank" rel="noreferrer">Kaynak <ExternalLink className="size-3.5" /></a><a className="inline-flex items-center gap-1 underline underline-offset-4" href={withVersion("/api/sales-invoices/export.csv", version)} download><Download className="size-3.5" /> Faturaları CSV'ye aktar</a></div>
        <h3 className="mb-2 mt-4 text-sm font-semibold">Zaman bölümleri</h3><ul className="flex flex-col gap-1 text-sm">{data.partitions.map((item) => <li key={item.name} className="flex flex-wrap justify-between gap-2 border-b py-1"><span>{item.name} · {formatDateTime(item.start)}–{formatDateTime(item.end)}</span><span>{formatInteger(item.invoices)} fatura · {formatInteger(item.rows)} satır · {formatInteger(item.candidates)} aday{item.product_context_coverage !== undefined ? ` · ürün geçmişi kapsamı ${formatNumber(item.product_context_coverage * 100)}% (${formatInteger(item.product_context_supported_lines ?? 0)} satır)` : ''}</span></li>)}</ul>
        <p className="mt-3 text-xs text-muted-foreground">{data.dataset.attribution}</p>{data.limitations.length > 0 && <details className="mt-3 rounded-lg border px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Kapsam ve sınırlamalar</summary><ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((x) => <li key={x}>{x}</li>)}</ul></details>}
      </Section>
    </div>}</Loadable>
    {version === 'v3' && <Loadable state={meta} rows={2}>{(data) => <PriceContextComparison experiment={data.price_context_experiment} />}</Loadable>}
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,1.1fr)]">
      <Section title="Gerçek fatura inceleme kuyruğu" description="Kaynak faturaları; iptal ve düzeltmeler kendi bağlamında incelenir. Enjekte edilmiş kayıtlar ayrı tutulur.">
        <div className="mb-4 flex w-full min-w-0 flex-wrap items-center gap-2">
          <Select value={partition} onValueChange={(v) => { setPartition(v); setPage(1); setSelected(null) }}><SelectTrigger size="sm" className="w-full sm:w-auto" aria-label="Fatura dönemi"><SelectValue /></SelectTrigger><SelectContent>{['test', 'calibration', 'train', 'all'].map((x) => <SelectItem key={x} value={x}>{x === 'all' ? 'Tüm bölümler' : x}</SelectItem>)}</SelectContent></Select>
          <Select value={channel} onValueChange={(v) => { setChannel(v as Channel); setPage(1); setSelected(null) }}><SelectTrigger size="sm" className="w-full sm:w-auto" aria-label="Fatura sinyali"><SelectValue /></SelectTrigger><SelectContent>{CHANNELS.map((x) => <SelectItem key={x.key} value={x.key}>{x.name}</SelectItem>)}</SelectContent></Select>
          <Input className="h-8 w-full min-w-0 sm:w-48" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Fatura, müşteri, ülke" aria-label="Fatura ara" />
        </div>
        <form className="mb-4 flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); if (lookup.trim()) setSelected(lookup.trim()) }}><Input className="h-9 min-w-48 flex-1" value={lookup} onChange={(event) => setLookup(event.target.value)} placeholder="Herhangi bir fatura numarasıyla aç" aria-label="Fatura numarasıyla kanıt aç" /><Button type="submit" variant="outline" disabled={!lookup.trim()}>Faturayı aç</Button></form>
        {candidates.error ? <ErrorBlock error={candidates.error} onRetry={candidates.reload} /> : <Loadable state={candidates} rows={5}>{(result) => <><p className="mb-3 text-sm text-muted-foreground">{formatInteger(result.total)} inceleme adayı</p><div className="flex flex-col gap-2">{result.items.map((item) => <button key={item.invoice_id} type="button" onClick={() => { setSelected(item.invoice_id); setLookup(item.invoice_id) }} aria-pressed={selected === item.invoice_id} className={`grid w-full gap-2 rounded-lg border p-3 text-left hover:bg-muted/60 sm:grid-cols-[1fr_auto] ${selected === item.invoice_id ? 'border-primary bg-muted/50' : ''}`}><span className="min-w-0"><span className="block truncate font-medium">Fatura {item.invoice_id}</span><span className="mt-1 block text-xs text-muted-foreground">{formatDateTime(item.invoice_date)} · müşteri {item.customer_id || '–'} · {item.country || '–'} · {formatInteger(item.line_count)} satır · {item.partition}</span><span className="mt-1 block text-xs text-muted-foreground">{item.findings.map((x) => x.title).join(' · ') || item.channels.join(' · ')}</span></span><span className="self-center text-sm tabular">Sıralama skoru {formatScore(item.score)} · {formatNumber(item.total_gbp)} GBP</span></button>)}{!result.items.length && <p className="py-6 text-center text-sm text-muted-foreground">Bu filtrelerle fatura bulunamadı.</p>}</div><Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(next) => { setPage(next); setSelected(null) }} /></>}</Loadable>}
      </Section>
      <Section title={selected ? `Kanıt · ${selected}` : 'Fatura kanıtı'}><EvidencePanel invoiceId={selected} version={version} /></Section>
    </div>
    <ControlledPanel version={version} />
    <BlindReviewPanel version={version} />
  </div>
}
