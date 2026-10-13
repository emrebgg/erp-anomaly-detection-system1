import { useEffect, useState } from 'react'

import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatNumber } from '@/lib/format'

type Signal = 'all' | 'sequence' | 'timing' | 'ood' | 'multiple'
interface FamilyRow {
  family: string; kind: string; records: number; candidate: number; observed_ordering: number
  code_match: number; coverage_recognized: number; old_mean_candidate: number
  local_sequence_candidate: number; local_timing_candidate: number
}
interface WorkloadRow {
  partition: string; cases: number; sequence_candidate: number; timing_candidate: number
  ood_candidate: number; review_candidate: number; combined_candidate: number
}
interface BroadReport {
  analysis_id: string; source_cases: number; source_events: number; local_candidates: number
  combined_candidates: number; extra_outside_legacy_queue: number; per_family: FamilyRow[]
  source_workload: WorkloadRow[]
}
interface BroadCandidate {
  case_id: string; item_category: string; purchase_document: string | number; partition: string
  review_tier: string; priority_percentile: number | null; sequence_candidate: boolean
  timing_candidate: boolean; ood_candidate: boolean
}
interface CandidatePage { items: BroadCandidate[]; total: number; page: number; page_size: number }
interface Coverage {
  status?: string
  supported_checks?: string[]
  unavailable_checks?: string[]
  issues?: unknown[]
  no_findings_does_not_prove_normality?: boolean
}
interface BroadCase {
  analysis_id: string; case: Record<string, unknown>; events: Record<string, unknown>[]; event_count: number
  events_truncated: boolean; typed: { findings: Record<string, unknown>[]; coverage: Coverage; rule_version: string }
  evaluation_context?: { full_source_trace_used?: boolean }
  local: null | { max_nll?: number | null; tail_nll?: number | null; gap_score?: number | null
    max_nll_percentile?: number | null; tail_nll_percentile?: number | null; gap_score_percentile?: number | null
    max_nll_calibration?: unknown; tail_nll_calibration?: unknown; gap_score_calibration?: unknown
    max_nll_threshold?: number | null; tail_nll_threshold?: number | null; gap_score_threshold?: number | null
    worst_transitions?: Record<string, unknown>[]; worst_gaps?: Record<string, unknown>[]; [key: string]: unknown }
  review_candidate: boolean; observed_ordering: unknown
}

const PAGE_SIZE = 20
const SIGNAL_NAMES: Record<Signal, string> = {
  all: 'Tüm sinyaller', sequence: 'Süreç sırası', timing: 'Zaman aralığı', ood: 'Benzerlerinden farklı', multiple: 'Birden fazla sinyal',
}

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(display).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function DataGrid({ values }: { values: Record<string, unknown> }) {
  const entries = Object.entries(values).filter(([, value]) => value !== undefined)
  if (!entries.length) return <p className="text-sm text-muted-foreground">Gösterilecek bağlam yok.</p>
  return <dl className="grid gap-x-5 sm:grid-cols-2">{entries.map(([key, value]) => <div key={key} className="min-w-0 border-b py-2 text-sm"><dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt><dd className="break-words font-medium">{display(value)}</dd></div>)}</dl>
}

function percentile(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value) ? `${formatNumber(value)} yüzdelik` : 'Kapsam yok'
}

function score(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value) ? formatNumber(value) : 'Kapsam yok'
}

function tierName(value: string): string {
  const names: Record<string, string> = {
    multiple_signals: 'Birden fazla sinyal',
    single_signal: 'Tek sinyal',
    no_signal: 'Sinyal yok',
  }
  return names[value] ?? value
}

function CoverageSummary({ coverage }: { coverage: Coverage }) {
  const statusNames: Record<string, string> = {
    assessed: 'Değerlendirme kapsamı mevcut',
    partial: 'Kısmi kapsam',
    invalid: 'Kapsam geçersiz',
    unsupported: 'Desteklenmeyen kapsam',
  }
  const unavailable = coverage.unavailable_checks ?? []
  const issues = coverage.issues ?? []
  return <div className="mb-2 rounded-md bg-muted/40 p-3 text-xs text-muted-foreground">
    <p>{statusNames[coverage.status ?? ''] ?? 'Kapsam bilgisi mevcut değil'} · {formatInteger(issues.length)} kapsam sorunu</p>
    {unavailable.length > 0 && <p className="mt-1">Değerlendirilemeyen kontroller: {unavailable.join(', ')}</p>}
    {coverage.no_findings_does_not_prove_normality && <p className="mt-1">Bulgu olmaması kaydın normal olduğunu kanıtlamaz.</p>}
  </div>
}

function FamilyMetrics({ rows }: { rows: FamilyRow[] }) {
  if (!rows.length) return <p className="text-sm text-muted-foreground">Aile özeti bulunmuyor.</p>
  return <div className="overflow-x-auto"><table className="w-full min-w-[64rem] text-left text-sm">
    <thead><tr className="border-b text-xs text-muted-foreground"><th className="py-2 pr-3">Bulgu ailesi</th><th className="px-3 py-2">Tür</th><th className="px-3 py-2 text-right">Kayıt sayısı</th><th className="px-3 py-2 text-right">Kuyruk adayı</th><th className="px-3 py-2 text-right">Gözlenen sıra</th><th className="px-3 py-2 text-right">Kod eşleşmesi</th><th className="px-3 py-2 text-right">Tam kapsam eşleşmesi</th><th className="px-3 py-2 text-right">Eski ortalama</th><th className="px-3 py-2 text-right">Yerel sıra</th><th className="py-2 pl-3 text-right">Yerel zaman</th></tr></thead>
    <tbody>{rows.map((row) => <tr key={`${row.family}-${row.kind}`} className="border-b"><th className="py-2 pr-3 font-medium">{row.family}</th><td className="px-3 py-2">{row.kind}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.records)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.candidate)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.observed_ordering)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.code_match)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.coverage_recognized)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.old_mean_candidate)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.local_sequence_candidate)}</td><td className="py-2 pl-3 text-right tabular">{formatInteger(row.local_timing_candidate)}</td></tr>)}</tbody>
  </table></div>
}

function ReportSummary() {
  const report = useApi<BroadReport>('/api/real-data/broad-report')
  return <Loadable state={report} rows={4}>{(data) => <div className="flex flex-col gap-4">
    <p className="text-xs text-muted-foreground">Birleşik analiz <code>{data.analysis_id}</code></p>
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
      <StatTile label="Kaynak vakalar" value={formatInteger(data.source_cases)} />
      <StatTile label="Kaynak olaylar" value={formatInteger(data.source_events)} />
      <StatTile label="Yerel sinyal adayları" value={formatInteger(data.local_candidates)} />
      <StatTile label="Birleşik adaylar" value={formatInteger(data.combined_candidates)} />
      <StatTile label="Eski kuyruğa ek" value={formatInteger(data.extra_outside_legacy_queue)} />
    </div>
    <Section title="Kontrol alarmları ve kapsam" description="Aile başına kaynak gözlemleri ve aday sayıları; bunlar insan doğrulaması veya gerçek precision/recall değildir.">
      <FamilyMetrics rows={data.per_family} />
    </Section>
    {data.source_workload.length > 0 && <SourceWorkload rows={data.source_workload} />}
  </div>}</Loadable>
}

function SourceWorkload({ rows }: { rows: WorkloadRow[] }) {
  return <Section title="Kaynak iş yükü" description="Bölüm başına aday sayıları; bu sayılar doğruluk oranı değildir."><div className="overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm"><thead><tr className="border-b text-xs text-muted-foreground"><th className="py-2 pr-3">Bölüm</th><th className="px-3 py-2 text-right">Vakalar</th><th className="px-3 py-2 text-right">Sıra</th><th className="px-3 py-2 text-right">Zaman</th><th className="px-3 py-2 text-right">OOD</th><th className="px-3 py-2 text-right">Yerel aday</th><th className="py-2 pl-3 text-right">Birleşik aday</th></tr></thead><tbody>{rows.map((row) => <tr key={row.partition} className="border-b"><th className="py-2 pr-3 font-medium">{row.partition}</th><td className="px-3 py-2 text-right tabular">{formatInteger(row.cases)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.sequence_candidate)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.timing_candidate)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.ood_candidate)}</td><td className="px-3 py-2 text-right tabular">{formatInteger(row.review_candidate)}</td><td className="py-2 pl-3 text-right tabular">{formatInteger(row.combined_candidate)}</td></tr>)}</tbody></table></div></Section>
}

function LocalSignals({ local }: { local: BroadCase['local'] }) {
  if (!local) return <div className="rounded-lg border border-dashed p-4"><h3 className="font-medium">Yerel sinyal yok</h3><p className="mt-1 text-sm text-muted-foreground">Bu kayıt için yerel karşılaştırma kapsamı kullanılamıyor. Bu, kaydın normal olduğunu göstermez.</p></div>
  const worstTransitions = local.worst_transitions ?? []
  const worstGaps = local.worst_gaps ?? []
  const extra = Object.fromEntries(Object.entries(local).filter(([key]) => ![
    'max_nll', 'tail_nll', 'gap_score', 'max_nll_percentile', 'tail_nll_percentile', 'gap_score_percentile',
    'max_nll_calibration', 'tail_nll_calibration', 'gap_score_calibration', 'max_nll_threshold',
    'tail_nll_threshold', 'gap_score_threshold', 'worst_transitions', 'worst_gaps',
  ].includes(key)))
  return <div className="flex flex-col gap-4">
    <div className="grid gap-3 sm:grid-cols-3">
      <StatTile label="Maksimum geçiş NLL" value={score(local.max_nll)} hint={`Eşik yüzdeliği: ${percentile(local.max_nll_percentile)}`} />
      <StatTile label="Üst kuyruk NLL" value={score(local.tail_nll)} hint={`Eşik yüzdeliği: ${percentile(local.tail_nll_percentile)}`} />
      <StatTile label="Zaman aralığı skoru" value={score(local.gap_score)} hint={`Eşik yüzdeliği: ${percentile(local.gap_score_percentile)}`} />
    </div>
    <div><h3 className="mb-2 text-sm font-medium">Kalibrasyon durumu ve eşik değerleri</h3><DataGrid values={{
      max_nll_calibration: local.max_nll_calibration, max_nll_threshold: local.max_nll_threshold,
      tail_nll_calibration: local.tail_nll_calibration, tail_nll_threshold: local.tail_nll_threshold,
      gap_score_calibration: local.gap_score_calibration, gap_score_threshold: local.gap_score_threshold,
    }} /></div>
    <SignalList title="En belirgin üç sıra geçişi" items={worstTransitions.slice(0, 3)} />
    <SignalList title="En belirgin üç zaman aralığı" items={worstGaps.slice(0, 3)} />
    {Object.keys(extra).length > 0 && <DataGrid values={extra} />}
  </div>
}

function SignalList({ title, items }: { title: string; items: Record<string, unknown>[] }) {
  return <div><h3 className="mb-2 text-sm font-medium">{title}</h3>{items.length ? <ol className="space-y-2">{items.map((item, index) => <li key={index} className="rounded-lg border p-3"><DataGrid values={item} /></li>)}</ol> : <p className="text-sm text-muted-foreground">Bu türde yerel sinyal bulunmuyor.</p>}</div>
}

const TRACE_PAGE_SIZE = 20

function SourceTrace({ caseId, data }: { caseId: string; data: BroadCase }) {
  const [page, setPage] = useState(1)
  const pageCount = Math.max(1, Math.ceil(data.events.length / TRACE_PAGE_SIZE))
  const visibleEvents = data.events.slice((page - 1) * TRACE_PAGE_SIZE, page * TRACE_PAGE_SIZE)
  return <div>
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div>
        <h3 className="text-sm font-semibold">Kaynak olay izi · {formatInteger(data.event_count)} olay</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          {data.events_truncated
            ? `Önizleme ${formatInteger(data.events.length)} olayla sınırlı; kaynak toplamı ${formatInteger(data.event_count)}. `
            : `Önizleme tüm ${formatInteger(data.event_count)} kaynak olayını içeriyor. `}
          {data.evaluation_context?.full_source_trace_used ? 'Sinyal değerlendirmesi tam kaynak izi kullandı.' : 'Sinyal değerlendirmesinde tam kaynak izi kullanımı doğrulanmadı.'}
        </p>
      </div>
      <a className="inline-flex w-fit items-center rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted"
        href={`/api/real-data/broad-cases/${encodeURIComponent(caseId)}/events.csv`}
        download={`bpi-kaynak-olaylari-${encodeURIComponent(caseId)}.csv`}>Tam olay izini indir (CSV)</a>
    </div>
    {data.events.length > TRACE_PAGE_SIZE && <div className="mb-3 flex items-center justify-between gap-3 text-sm">
      <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))}>Önceki olaylar</Button>
      <span className="tabular text-muted-foreground">Sayfa {page} / {pageCount} · {TRACE_PAGE_SIZE} olaylık sayfalar</span>
      <Button size="sm" variant="outline" disabled={page >= pageCount} onClick={() => setPage((current) => Math.min(pageCount, current + 1))}>Sonraki olaylar</Button>
    </div>}
    <ol className="flex flex-col gap-2">{visibleEvents.map((event, index) => {
      const eventId = event.event_id ?? event.id ?? event.source_event_id
      const activity = event.activity ?? event.event ?? event.step ?? event.activity_label ?? event.process_activity
      const resource = event.resource ?? event.resource_id ?? event.user_id ?? event.user ?? event.org_resource
      return <li key={`${display(event.timestamp)}-${display(eventId)}-${index}`} className="rounded-lg border p-3">
        <div className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[minmax(10rem,1fr)_minmax(9rem,auto)]">
          <p className="min-w-0 break-words font-medium">{display(activity)}</p>
          <p className="text-xs tabular text-muted-foreground sm:text-right">{display(event.timestamp)}</p>
          <p className="text-xs text-muted-foreground">Olay kimliği: {display(eventId)}</p>
          <p className="break-words text-xs text-muted-foreground sm:text-right">Kaynak: {display(resource)}</p>
        </div>
        <details className="mt-2 border-t pt-2 text-xs">
          <summary className="cursor-pointer text-muted-foreground">Ham olay alanlarını göster</summary>
          <div className="mt-2"><DataGrid values={event} /></div>
        </details>
      </li>
    })}</ol>
  </div>
}

function CaseEvidence({ caseId }: { caseId: string | null }) {
  const evidence = useApi<BroadCase>(caseId ? `/api/real-data/broad-cases/${encodeURIComponent(caseId)}` : null)
  if (!caseId) return <p className="text-sm text-muted-foreground">Bir aday seçin veya bir kaynak vaka kimliği girin.</p>
  return <Loadable state={evidence} rows={5}>{(data) => <div className="flex flex-col gap-4">
    <Alert><AlertTitle>İnceleme yönlendirmesi</AlertTitle><AlertDescription>Tier ve yerel sinyaller yalnız gözden geçirme önceliği verir. Skorlar olasılık değildir; bulgular hile veya hukuki sonuç kanıtı değildir. Gerçek precision/recall ölçülmedi.</AlertDescription></Alert>
    <div><h3 className="mb-2 text-sm font-semibold">Vaka ve inceleme kapsamı</h3><DataGrid values={{ ...data.case, review_candidate: data.review_candidate, observed_ordering: data.observed_ordering, analysis_id: data.analysis_id }} /></div>
    <div><h3 className="mb-2 text-sm font-semibold">Türlendirilmiş kaynak bulguları</h3><p className="mb-2 text-xs text-muted-foreground">Kural sürümü: {data.typed.rule_version}</p><CoverageSummary coverage={data.typed.coverage} /><SignalList title="Türlendirilmiş bulgular" items={data.typed.findings} /></div>
    <Section title="Yerel karşılaştırmalar" description="Yalnız benzer kaynak grupları ve zaman bağlamında kullanılan sıralama/süre sinyalleri."><LocalSignals local={data.local} /></Section>
    <SourceTrace key={caseId} caseId={caseId} data={data} />
  </div>}</Loadable>
}

export function BroadReview() {
  const [signal, setSignal] = useState<Signal>('all')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState('')
  const [typedCase, setTypedCase] = useState('')
  const [requestedCase, setRequestedCase] = useState('')
  useEffect(() => {
    const timer = setTimeout(() => { setQuery(search); setPage(1) }, 250)
    return () => clearTimeout(timer)
  }, [search])
  const params = new URLSearchParams({ q: query, page: String(page), page_size: String(PAGE_SIZE), signal })
  const candidates = useApi<CandidatePage>(`/api/real-data/broad-candidates?${params}`)
  const selectedId = requestedCase || selected

  return <Section title="Geniş kapsamlı gerçek veri incelemesi" description="Birleşik kuyruk süreç, zaman ve yerel benzerlik sinyallerini vaka düzeyinde sunar; her aile kendi kapsamıyla değerlendirilir.">
    <div className="flex flex-col gap-5">
      <Alert><AlertTitle>Etiketli gerçek doğruluk ölçümü yok</AlertTitle><AlertDescription>Bu özet iş yükü ve kaynak kapsama analizidir. Yerel skorlar olasılık veya hile iddiası değildir; doğrulanmış gerçek precision/recall hesaplanmadı. Kaynakta gözlenen sıra bulguları ile model adayları ayrı gösterilir.</AlertDescription></Alert>
      <ReportSummary />
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,1.15fr)]">
        <Section title="Birleşik inceleme adayları" description="Sinyal ailelerine göre filtreleyin veya vaka/ belge kimliğiyle arayın." action={<div className="flex flex-wrap gap-2">
          <Select value={signal} onValueChange={(value) => { setSignal(value as Signal); setPage(1); setSelected(''); setRequestedCase('') }}><SelectTrigger size="sm" aria-label="Sinyal ailesi"><SelectValue /></SelectTrigger><SelectContent>{Object.entries(SIGNAL_NAMES).map(([key, value]) => <SelectItem key={key} value={key}>{value}</SelectItem>)}</SelectContent></Select>
          <Input className="h-8 w-48" value={search} onChange={(event) => { setSearch(event.target.value); setSelected(''); setRequestedCase('') }} placeholder="Vaka veya belge ara" aria-label="Birleşik adaylarda ara" />
        </div>}>
          <Loadable state={candidates} rows={5}>{(result) => <>
            <p className="mb-3 text-sm text-muted-foreground">{formatInteger(result.total)} aday · bu sayı doğruluk metriği değildir.</p>
            <ul className="flex flex-col gap-2">{result.items.map((item) => <li key={item.case_id}><button type="button" onClick={() => { setSelected(item.case_id); setRequestedCase('') }} aria-pressed={selectedId === item.case_id} className={`grid w-full gap-2 rounded-lg border p-3 text-left hover:bg-muted/60 sm:grid-cols-[1fr_auto] ${selectedId === item.case_id ? 'border-primary bg-muted/50' : ''}`}>
              <span className="min-w-0"><span className="block truncate font-medium">Belge {item.purchase_document} · vaka {item.case_id}</span><span className="mt-1 block text-xs text-muted-foreground">{item.item_category} · {item.partition} · {tierName(item.review_tier)}</span></span>
              <span className="flex flex-wrap items-center gap-2 self-center text-xs"><span>{item.sequence_candidate ? 'Sıra' : ''}</span><span>{item.timing_candidate ? 'Zaman' : ''}</span><span>{item.ood_candidate ? 'Eğitimde görülmeyen olay grubu' : ''}</span><span className="tabular">Öncelik yüzdeliği {item.priority_percentile === null ? '–' : formatNumber(item.priority_percentile)}</span></span>
            </button></li>)}{!result.items.length && <li className="py-6 text-center text-sm text-muted-foreground">Bu filtrelerle aday bulunamadı.</li>}</ul>
            <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(next) => { setPage(next); setSelected(''); setRequestedCase('') }} />
          </>}</Loadable>
        </Section>
        <div className="flex flex-col gap-5">
          <Section title="Kaynak vaka ara" description="Herhangi bir BPI vaka kimliği için kaynak izini açın.">
            <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); const value = typedCase.trim(); if (value) { setRequestedCase(value); setSelected('') } }}><Input value={typedCase} onChange={(event) => setTypedCase(event.target.value)} placeholder="Vaka kimliği" aria-label="Kaynak vaka kimliği" /><Button type="submit" disabled={!typedCase.trim()}>Vaka aç</Button></form>
          </Section>
          <Section title={selectedId ? `Vaka kanıtı · ${selectedId}` : 'Vaka kanıtı'}><CaseEvidence caseId={selectedId || null} /></Section>
        </div>
      </div>
    </div>
  </Section>
}

