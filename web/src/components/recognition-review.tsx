import { useState, type FormEvent } from 'react'
import { Download } from 'lucide-react'

import { Loadable, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

type Domain = 'sales' | 'procurement'

interface RecognitionFinding {
  code: string
  title: string
  severity: string | number
  evidence_status: 'observed_deviation' | 'review_signal'
  explanation: string
  source_event_ids: (string | number)[]
  observed: unknown
  expected: unknown
  limitations: string[]
}

interface RecognitionReport {
  version: string
  analysis_id: string
  evaluation_kind: 'controlled_record_interventions'
  real_precision: null
  real_recall: null
  rule_catalog: Record<string, unknown>[]
  source_audit: Record<string, unknown>
  controlled_metrics: Record<string, unknown>
  controlled_type_metrics?: unknown
  limitations: string[]
}

interface ExampleList {
  analysis_id: string
  total: number
  items: { example_id: string; domain: string; scenario: string; label_kind: string }[]
}

interface RecognitionExample {
  analysis_id: string
  example_id: string
  domain: string
  scenario: string
  label_kind: 'controlled_injected_deviation' | 'unchanged_source' | 'hard_negative' | string
  header?: Record<string, unknown>
  case?: Record<string, unknown>
  items?: Record<string, unknown>[]
  events?: Record<string, unknown>[]
  customers?: Record<string, unknown>[]
  addresses?: Record<string, unknown>[]
  changes?: Record<string, unknown>[]
  findings?: RecognitionFinding[]
  [key: string]: unknown
}

interface RecognitionResponse {
  analysis_id: string
  source_analysis_id: string
  document_id?: string
  case_id?: string
  header?: Record<string, unknown>
  item_total?: number
  items?: Record<string, unknown>[]
  items_truncated?: boolean
  customer_total?: number
  customers?: Record<string, unknown>[]
  address_total?: number
  addresses?: Record<string, unknown>[]
  master_context_complete?: boolean
  case?: Record<string, unknown>
  source_event_count?: number
  events?: Record<string, unknown>[]
  events_truncated?: boolean
  findings: RecognitionFinding[]
  limitations: string[]
}

interface SourceFindingItem {
  case_id: string
  purchase_document: string
  item_category: string
  codes: string[]
  status: 'observed_deviation' | 'review_signal'
  event_count: number
  findings: RecognitionFinding[]
}

interface SourceFindingPage {
  analysis_id: string
  items: SourceFindingItem[]
  total: number
  page: number
  page_size: number
}

const LABEL_KIND: Record<string, string> = {
  controlled_injected_deviation: 'Kontrollü müdahale',
  controlled_intervention: 'Kontrollü müdahale',
  unchanged_source: 'Değiştirilmemiş kaynak kaydı',
  hard_negative: 'Zor negatif örnek',
  predefined_hard_control: 'Önceden tanımlı zor kontrol',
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
  if (!entries.length) return <p className="text-sm text-muted-foreground">Alan yok.</p>
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {entries.map(([key, value]) => <div key={key} className="min-w-0 border-b py-2 text-sm"><dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt><dd className="break-words font-medium">{display(value)}</dd></div>)}
    </dl>
  )
}

function metricValue(value: unknown): string {
  if (typeof value === 'number' && Number.isFinite(value)) return formatInteger(value)
  return display(value)
}

function rateValue(value: unknown): string {
  return typeof value === 'number' && Number.isFinite(value) ? formatPercent(value) : display(value)
}

function populationValue(value: unknown): string {
  if (typeof value === 'number') return formatInteger(value)
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    const entries = Object.entries(value as Record<string, unknown>)
      .filter(([, count]) => typeof count === 'number')
      .map(([key, count]) => `${key === 'orders' ? 'sipariş' : key === 'items' ? 'kalem' : key}: ${formatInteger(count as number)}`)
    if (entries.length) return entries.join(' · ')
  }
  return display(value)
}

function controlledTypeRows(value: unknown): Record<string, unknown>[] {
  if (Array.isArray(value)) return value as Record<string, unknown>[]
  if (value && typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>).map(([scenario, metrics]) => ({
      scenario,
      ...(metrics && typeof metrics === 'object' ? metrics as Record<string, unknown> : { result: metrics }),
    }))
  }
  return []
}

function EvidenceValue({ value }: { value: unknown }) {
  const names: Record<string, string> = { activity: 'Olay', timestamp: 'Zaman', event_id: 'Olay kimliği' }
  const activities: Record<string, string> = {
    'Record Goods Receipt': 'Mal kabul', 'Record Invoice Receipt': 'Fatura girişi',
    'Clear Invoice': 'Fatura kapatma', 'Create Purchase Order Item': 'Sipariş kalemi oluşturma',
  }
  if (Array.isArray(value)) return <div className="space-y-2">{value.map((item, index) => <div key={index} className="rounded-md border bg-muted/20 p-2"><EvidenceValue value={item} /></div>)}</div>
  if (value !== null && typeof value === 'object') return (
    <dl className="space-y-2">
      {Object.entries(value).map(([key, item]) => <div key={key} className="min-w-0">
        <dt className="text-xs text-muted-foreground">{names[key] ?? key.replaceAll('_', ' ')}</dt>
        <dd className="break-words text-sm">{key === 'activity' && typeof item === 'string' ? activities[item] ?? item : key === 'timestamp' && typeof item === 'string' ? item.replace('T', ' ').replace('+00:00', ' UTC').replace(/Z$/, ' UTC') : item !== null && typeof item === 'object' ? <EvidenceValue value={item} /> : display(item)}</dd>
      </div>)}
    </dl>
  )
  return <p className="break-words text-sm leading-relaxed">{display(value)}</p>
}

function Findings({ findings }: { findings: RecognitionFinding[] }) {
  if (!findings.length) {
    return <p className="rounded-md border bg-muted/30 p-3 text-sm text-muted-foreground">Bu kayıt için türlendirilmiş bulgu üretilmedi. Bu sonuç kaydın normal olduğunu kanıtlamaz.</p>
  }
  return (
    <div className="flex flex-col gap-3">
      {findings.map((finding, index) => (
        <article key={`${finding.code}-${index}`} className="rounded-lg border p-3">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="font-medium">{finding.title}</h4>
            <span className="rounded bg-muted px-2 py-0.5 text-xs">{finding.evidence_status === 'observed_deviation' ? 'Gözlenen kaynak sapması' : 'İnceleme sinyali'}</span>
            <span className="text-xs text-muted-foreground">Önem: {display(finding.severity)}</span>
          </div>
          <p className="mt-2 text-sm leading-relaxed">{finding.explanation}</p>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            <div className="min-w-0"><h5 className="mb-1 text-xs font-semibold text-muted-foreground">Gözlenen</h5><EvidenceValue value={finding.observed} /></div>
            <div className="min-w-0"><h5 className="mb-1 text-xs font-semibold text-muted-foreground">Beklenen</h5><EvidenceValue value={finding.expected} /></div>
          </div>
          {finding.source_event_ids.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Kaynak olay kimlikleri: {finding.source_event_ids.map(String).join(', ')}</p>}
          {finding.limitations.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted-foreground">{finding.limitations.map((item, itemIndex) => <li key={itemIndex}>{item}</li>)}</ul>}
        </article>
      ))}
    </div>
  )
}

function ControlledMetrics({ values, typeMetrics }: { values: Record<string, unknown>; typeMetrics?: unknown }) {
  const rates = ['precision', 'recall', 'f1', 'specificity', 'type_recognition_accuracy']
  const counts = Object.fromEntries(Object.entries(values).filter(([key, value]) =>
    key !== 'by_type' && !rates.includes(key) && value !== undefined,
  ))
  const byType = controlledTypeRows(typeMetrics ?? values.by_type ?? values.controlled_type_metrics)
  const rateNames: Record<string, string> = {
    precision: 'Kontrollü örnek P', recall: 'Kontrollü örnek R', f1: 'Kontrollü örnek F1',
    specificity: 'Kontrollü özgüllük', type_recognition_accuracy: 'Tür eşleşmesi',
  }
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {rates.filter((key) => values[key] !== undefined).map((key) => <StatTile key={key} label={rateNames[key] ?? key} value={rateValue(values[key])} hint="Yalnız kontrollü örnek; gerçek veri metriği değil" />)}
      </div>
      <DataGrid values={counts} />
      {byType.length > 0 && <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b">{['Senaryo', 'Kayıt', 'TP', 'FP', 'FN', 'TN', 'P', 'R', 'F1'].map((label) => <th key={label} className="px-2 py-2 font-medium">{label}</th>)}</tr></thead><tbody>{byType.map((row, index) => <tr key={`${String(row.scenario ?? row.type ?? index)}-${index}`} className="border-b"><td className="px-2 py-2">{String(row.scenario ?? row.type ?? '–')}</td>{['records', 'tp', 'fp', 'fn', 'tn'].map((key) => <td key={key} className="px-2 py-2">{metricValue(row[key])}</td>)}{['precision', 'recall', 'f1'].map((key) => <td key={key} className="px-2 py-2">{rateValue(row[key])}</td>)}</tr>)}</tbody></table></div>}
    </div>
  )
}

function SourceFindingQueue({ onOpen }: { onOpen: (caseId: string) => void }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('observed_deviation')
  const [page, setPage] = useState(1)
  const params = new URLSearchParams({ q: query, page: String(page), page_size: '20', status })
  const state = useApi<SourceFindingPage>(`/api/real-data/recognition-source-findings?${params}`)
  return (
    <Section title="Kaynak izinde türlendirilmiş bulgular" description="Tüm BPI kaynak vakalarındaki kural bulguları; istatistiksel aday kuyruğundan ayrıdır ve gerçek hile doğrulaması değildir.">
      <div className="flex flex-col gap-3">
        <form className="flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); setPage(1); setQuery(search.trim()) }}>
          <Input className="min-w-52 flex-1" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Vaka, satınalma belgesi, kategori veya bulgu kodu" aria-label="Kaynak bulgularında ara" />
          <Select value={status} onValueChange={(value) => { setStatus(value); setPage(1) }}><SelectTrigger aria-label="Kaynak bulgu durumu"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="observed_deviation">Gözlenen sapmalar</SelectItem><SelectItem value="review_signal">İnceleme sinyalleri</SelectItem><SelectItem value="all">Tümü</SelectItem></SelectContent></Select>
          <Button type="submit">Ara</Button>
        </form>
        <Loadable state={state} rows={4}>
          {(data) => <div className="flex flex-col gap-2">
            <p className="text-xs text-muted-foreground">{formatInteger(data.total)} vaka · kaynak analiz <code>{data.analysis_id}</code></p>
            {data.items.map((item) => <article key={item.case_id} className="rounded-lg border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2"><div><p className="font-medium">Satınalma belgesi {item.purchase_document}</p><p className="text-xs text-muted-foreground">Vaka {item.case_id} · kategori {item.item_category} · {formatInteger(item.event_count)} olay</p></div><span className="rounded bg-muted px-2 py-1 text-xs">{item.status === 'observed_deviation' ? 'Gözlenen sapma' : 'İnceleme sinyali'}</span></div>
              <p className="mt-2 text-xs text-muted-foreground">Türler: {item.codes.join(', ') || '–'}</p>
              <div className="mt-3"><Findings findings={item.findings} /></div>
              <Button className="mt-3" variant="outline" size="sm" onClick={() => onOpen(item.case_id)}>Tam kaynak izini aç</Button>
            </article>)}
            {data.total > 20 && <div className="flex items-center justify-between"><Button variant="outline" disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>Önceki</Button><span className="text-xs">Sayfa {data.page} / {Math.max(1, Math.ceil(data.total / data.page_size))}</span><Button variant="outline" disabled={page >= Math.ceil(data.total / data.page_size)} onClick={() => setPage((current) => current + 1)}>Sonraki</Button></div>}
          </div>}
        </Loadable>
      </div>
    </Section>
  )
}

function ExampleDetail({ exampleId, domain }: { exampleId: string | null; domain: Domain }) {
  const url = exampleId ? `/api/${domain === 'sales' ? 'sales-real' : 'real-data'}/recognition-examples/${encodeURIComponent(exampleId)}` : null
  const state = useApi<RecognitionExample>(url)
  if (!exampleId) return <p className="text-sm text-muted-foreground">Bir kontrollü örnek seçin.</p>
  return (
    <Loadable state={state} rows={4}>
      {(example) => {
        const knownKeys = new Set(['analysis_id', 'example_id', 'domain', 'scenario', 'label_kind', 'header', 'case', 'items', 'events', 'customers', 'addresses', 'changes', 'findings'])
        const extra = Object.fromEntries(Object.entries(example).filter(([key]) => !knownKeys.has(key)))
        return (
          <div className="flex flex-col gap-4">
            <Alert>
              <AlertTitle>{LABEL_KIND[example.label_kind] ?? 'Kontrollü örnek'}</AlertTitle>
              <AlertDescription>{example.scenario} Bu örnek, kontrollü deney girdisidir; gerçek olayların doğruluk ölçümü değildir.</AlertDescription>
            </Alert>
            <a className="inline-flex w-fit items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted" href={url ?? undefined} download={`kontrollu-ornek-${encodeURIComponent(example.example_id)}.json`}><Download className="size-4" /> Örneği JSON indir</a>
            {example.header && <Section title="Kontrollü örnek başlığı"><DataGrid values={example.header} /></Section>}
            {example.case && <Section title="Özgün vaka"><DataGrid values={example.case} /></Section>}
            {example.changes && <Section title="Kontrollü değişiklikler"><div className="flex flex-col gap-2">{example.changes.map((change, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={change} /></div>)}</div></Section>}
            {example.items && <Section title={`Sipariş kalemleri · ${formatInteger(example.items.length)}`}><div className="flex flex-col gap-2">{example.items.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
            {example.customers && <Section title="İlgili müşteri kayıtları"><div className="flex flex-col gap-2">{example.customers.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
            {example.addresses && <Section title="İlgili adres kayıtları"><div className="flex flex-col gap-2">{example.addresses.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
            {example.events && <Section title={`Kaynak olay izi · ${formatInteger(example.events.length)}`}><div className="flex flex-col gap-2">{example.events.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
            {example.findings && <Section title="Türlendirilmiş bulgular"><Findings findings={example.findings} /></Section>}
            {Object.keys(extra).length > 0 && <Section title="Ek bağlam"><DataGrid values={extra} /></Section>}
          </div>
        )
      }}
    </Loadable>
  )
}

export function RecognitionReview({ domain, entityLabel }: { domain: Domain; entityLabel: string }) {
  const base = domain === 'sales' ? '/api/sales-real' : '/api/real-data'
  const title = domain === 'sales' ? 'Kaynak sipariş tutarlılığı bulguları' : 'Satınalma süreç izi bulguları'
  const report = useApi<RecognitionReport>(`${base}/recognition-report`)
  const examples = useApi<ExampleList>(`${base}/recognition-examples`)
  const [exampleId, setExampleId] = useState('')
  const [typedId, setTypedId] = useState('')
  const [requestedId, setRequestedId] = useState('')
  const entityPath = domain === 'sales' ? `documents/${encodeURIComponent(requestedId)}/recognition` : `cases/${encodeURIComponent(requestedId)}/recognition`
  const findingState = useApi<RecognitionResponse>(requestedId ? `${base}/${entityPath}` : null)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = typedId.trim()
    if (!value) return
    setRequestedId(value)
  }

  return (
    <Section title={title} description="Bağımsız, ek bir kural deneyi. Mevcut istatistiksel kuyrukları ve kör örneklemi değiştirmez.">
      <div className="flex flex-col gap-5">
        <Alert>
          <AlertTitle>Gerçek doğruluk metriği yok</AlertTitle>
          <AlertDescription>Bu veri kümelerinde doğrulanmış hile etiketleri yoktur. Rapor yalnız kontrollü değişiklik deneylerinin sonuçlarını verir; üretim verisinde P/R veya hukuki sonuç çıkarılamaz. Bulgusuz kayıt da normal olduğunun kanıtı değildir.</AlertDescription>
        </Alert>
        <Loadable state={report} rows={4}>
          {(data) => (
            <div className="flex flex-col gap-4">
              <p className="text-xs text-muted-foreground">Deney sürümü {data.version} · analiz <code>{data.analysis_id}</code></p>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <StatTile label={domain === 'sales' ? 'Kaynak kapsamı' : 'Kaynak vaka kümesi'} value={domain === 'procurement' && typeof data.source_audit.records === 'number' ? formatInteger(data.source_audit.records) : populationValue(data.source_audit.population)} hint={domain === 'procurement' ? String(data.source_audit.population ?? '') : undefined} />
                <StatTile label="Gözlenen kaynak sapmaları" value={formatInteger(Number(data.source_audit.records_with_observed_deviation ?? 0))} hint="Kaynak/iş kuralı bulgusu; hile doğrulaması değildir" />
                <StatTile label="İnceleme sinyalli kayıtlar" value={formatInteger(Number(data.source_audit.records_with_review_signal ?? 0))} />
                {domain === 'sales' && data.source_audit.orphan_items_without_source_header !== undefined && <StatTile label="Başlıksız kalem satırı" value={formatInteger(Number(data.source_audit.orphan_items_without_source_header))} hint="Kaynak anahtar tutarlılığı sayımı" />}
                <StatTile label="Gerçek hile P/R" value="Ölçülmedi" hint="Etiket yok" />
              </div>
              <Section title="Kontrollü kayıt müdahaleleri" description="Bu metrikler yalnız kontrollü örneklerdeki bilinen değişiklikleri değerlendirir; gerçek veri doğruluğu değildir.">
                <ControlledMetrics values={data.controlled_metrics} typeMetrics={data.controlled_type_metrics} />
              </Section>
              <Section title="Bulgu türleri"><div className="flex flex-col gap-2">{data.rule_catalog.map((rule, index) => <div key={String(rule.code ?? index)} className="rounded-lg border p-3"><DataGrid values={rule} /></div>)}</div></Section>
              {data.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>}
            </div>
          )}
        </Loadable>
        <div className="grid items-start gap-5 xl:grid-cols-2">
          <Section title="Herhangi bir kaynak kaydını değerlendir" description={`${entityLabel} girerek tek bir kaynak kaydı için bulguları isteyin.`}>
            <form className="flex flex-wrap gap-2" onSubmit={submit}>
              <Input className="min-w-52 flex-1" value={typedId} onChange={(event) => { setTypedId(event.target.value); setRequestedId('') }} placeholder={entityLabel} aria-label={entityLabel} />
              <Button type="submit" disabled={!typedId.trim()}>Kaynağı değerlendir</Button>
            </form>
            {requestedId && <Loadable state={findingState} rows={4}>
              {(result) => <div className="mt-4 flex flex-col gap-3">
                <p className="text-xs text-muted-foreground">Kaynak: {result.document_id ?? result.case_id} · tanıma analizi <code>{result.analysis_id}</code></p>
                <a className="inline-flex w-fit items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted" href={`${base}/${entityPath}`} download={`kaynak-tanima-${encodeURIComponent(requestedId)}.json`}><Download className="size-4" /> Kaynak ve bulguları JSON indir</a>
                <Findings findings={result.findings} />
                {result.header && <Section title="Kaynak sipariş başlığı"><DataGrid values={result.header} /></Section>}
                {result.item_total !== undefined && <Section title={`Kaynak kalemleri · ${formatInteger(result.item_total)} toplam`} description={result.items_truncated ? 'Önizleme ilk 200 satırla sınırlı; denetim tüm satırlarda çalıştı.' : 'Denetim ve gösterilen liste tüm kaynak kalemlerini kapsar.'}><div className="flex flex-col gap-2">{(result.items ?? []).map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div>{result.customers && <p className="mt-2 text-xs text-muted-foreground">Müşteri bağlamı: {formatInteger(result.customer_total)} kayıt, {result.customers.length} gösteriliyor. Adresler: {formatInteger(result.address_total)} kayıt, {result.addresses?.length ?? 0} gösteriliyor. Anahtar kapsamı tam: {result.master_context_complete ? 'evet' : 'hayır'}.</p>}</Section>}
                {result.customers && <Section title={`İlgili müşteri ana verisi · ${formatInteger(result.customer_total)} toplam`}><div className="flex flex-col gap-2">{result.customers.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
                {result.addresses && <Section title={`İlgili adres ana verisi · ${formatInteger(result.address_total)} toplam`}><div className="flex flex-col gap-2">{result.addresses.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
                {result.case && <Section title="Kaynak vaka"><DataGrid values={result.case} /></Section>}
                {result.events && <Section title={`Kaynak olay izi · ${formatInteger(result.source_event_count)} toplam`} description={result.events_truncated ? 'Önizleme ilk 2.000 olayla sınırlı; bulgular tam olay izinde hesaplandı.' : 'Değerlendirme tam kaynak olay izini kapsar.'}><div className="flex flex-col gap-2">{result.events.map((item, index) => <div key={index} className="rounded-lg border p-3"><DataGrid values={item} /></div>)}</div></Section>}
                {result.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">{result.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>}
              </div>}
            </Loadable>}
          </Section>
          <Section title="Kontrollü örnek kayıtlar" description="Değişiklik öncesi/sonrası örnekleri ve sınırlı anlamları; bu demo kayıtlara kalıcı karar yazılmaz.">
            <Loadable state={examples} rows={2}>
              {(data) => <div className="flex flex-col gap-3"><p className="text-xs text-muted-foreground">{formatInteger(data.total)} örnek · analiz <code>{data.analysis_id}</code></p><Select value={exampleId} onValueChange={setExampleId}><SelectTrigger aria-label="Kontrollü örnek seçin"><SelectValue placeholder="Örnek seçin" /></SelectTrigger><SelectContent>{data.items.map((item) => <SelectItem key={item.example_id} value={item.example_id}>{item.scenario} · {LABEL_KIND[item.label_kind] ?? item.label_kind}</SelectItem>)}</SelectContent></Select><ExampleDetail exampleId={exampleId || null} domain={domain} /></div>}
            </Loadable>
          </Section>
        </div>
        {domain === 'procurement' && <SourceFindingQueue onOpen={(caseId) => { setTypedId(caseId); setRequestedId(caseId) }} />}
      </div>
    </Section>
  )
}
