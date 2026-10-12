import { Download, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'

import { PageHeader } from '@/components/layout/app-shell'
import { RecognitionReview } from '@/components/recognition-review'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { formatDateTime, formatInteger, formatNumber, formatScore } from '@/lib/format'

type Channel = 'all' | 'isolation_forest' | 'cohort' | 'relationships' | 'data_quality'

interface SalesMeta {
  analysis_id: string
  dataset: { name: string; source_url: string; license: string; description: string }
  population: { orders: number; items: number; customers: number; addresses: number }
  candidate_count: number
  detectors: { key: string; name: string; threshold: number | null }[]
  partitions: { name: string; orders: number; start: string; end: string; candidates: number }[]
  real_precision: null
  real_recall: null
  limitations: string[]
  validation_policy: Record<string, unknown>
  source_integrity_verified: boolean
}

interface SalesCandidate {
  document_id: string
  created: string
  customer_id: string
  item_count: number
  score: number
  channels: string[]
  partition: string
}

interface SalesCandidatePage {
  items: SalesCandidate[]
  total: number
  page: number
  page_size: number
}

interface SalesEvidence {
  analysis_id: string
  document_id: string
  header: Record<string, unknown>
  items: Record<string, unknown>[]
  item_total: number
  item_limit: number
  customer: Record<string, unknown> | null
  address: Record<string, unknown> | null
  components: { detector: string; score: number; threshold: number | null; flagged: boolean; details: Record<string, unknown> }[]
  findings: { code: string; title: string; meaning: string }[]
  limitations: string[]
  fraud_confirmed: false
  legal_violation_confirmed: false
}

interface BlindedSample {
  analysis_id: string
  total: number
  items: { document_id: string; partition: string }[]
}

interface BlindedEvidence {
  analysis_id: string
  document_id: string
  header: Record<string, unknown>
  items: Record<string, unknown>[]
  item_total: number
  item_limit: number
  customer: Record<string, unknown> | null
  address: Record<string, unknown> | null
  blinded_review: true
  limitations: string[]
}

const PAGE_SIZE = 25
const CHANNELS: { key: Channel; name: string }[] = [
  { key: 'all', name: 'Tüm kanallar' },
  { key: 'isolation_forest', name: 'İstatistiksel' },
  { key: 'cohort', name: 'Benzer siparişler' },
  { key: 'relationships', name: 'İlişkiler' },
  { key: 'data_quality', name: 'Veri kalitesi' },
]

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(display).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function FieldGrid({ values }: { values: Record<string, unknown> }) {
  const fields = Object.entries(values).filter(([, value]) => value !== null && value !== undefined && value !== '')
  if (!fields.length) return <p className="text-sm text-muted-foreground">Bu kayıt için alan yok.</p>
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {fields.map(([key, value]) => (
        <div key={key} className="min-w-0 border-b py-2 text-sm">
          <dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt>
          <dd className="break-words font-medium">{display(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function SalesEvidencePanel({ documentId, detectors }: { documentId: string | null; detectors: SalesMeta['detectors'] }) {
  const state = useApi<SalesEvidence>(documentId ? `/api/sales-real/documents/${encodeURIComponent(documentId)}/evidence` : null)
  if (!documentId) return <p className="text-sm text-muted-foreground">Kanıt paketini görmek için bir sipariş seçin.</p>
  const detectorNames = new Map(detectors.map((item) => [item.key, item.name]))
  return (
    <Loadable state={state} rows={5}>
      {(evidence) => (
        <div className="flex flex-col gap-4">
          <Alert>
            <AlertTitle>Gerçek satış verisi · etiketlenmemiş</AlertTitle>
            <AlertDescription>
              Bu kanıt paketi ERP tablolarından üretilmiş inceleme sinyalleridir. Hile veya hukuki ihlal doğrulanmış değildir; skorlar hile olasılığı değildir.
            </AlertDescription>
          </Alert>
          <Section title="Sipariş özeti">
            <FieldGrid values={{ document_id: evidence.document_id, ...evidence.header }} />
          </Section>
          <div className="grid gap-4 lg:grid-cols-2">
            <Section title="Müşteri"><FieldGrid values={evidence.customer ?? {}} /></Section>
            <Section title="Adres"><FieldGrid values={evidence.address ?? {}} /></Section>
          </div>
          <Section title="Model ve ilişki bileşenleri" description="Bileşen skorları karşılık gelen eşiklerle birlikte gösterilir; kalibre edilmiş hile olasılığı değildir.">
            {evidence.components.length ? (
              <div className="flex flex-col gap-3">
                {evidence.components.map((component) => (
                  <div key={component.detector} className="rounded-lg border p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-medium">{detectorNames.get(component.detector) ?? component.detector}</h3>
                      <span className="text-sm tabular">Skor {formatScore(component.score)} · {component.threshold === null ? `koşul ${component.flagged ? 'sağlandı' : 'sağlanmadı'}` : `eşik ${formatScore(component.threshold)} · ${component.flagged ? 'eşik üstü' : 'eşik altı'}`}</span>
                    </div>
                    <div className="mt-2"><FieldGrid values={component.details} /></div>
                  </div>
                ))}
              </div>
            ) : <p className="text-sm text-muted-foreground">Bu sipariş için bileşen bilgisi yok.</p>}
          </Section>
          <Section title={`Sipariş satırları · ${formatInteger(evidence.item_total)} toplam`} description={evidence.item_total > evidence.items.length ? `İlk ${formatInteger(evidence.item_limit)} satır gösteriliyor.` : undefined}>
            {evidence.items.length ? (
              <div className="flex flex-col gap-3">
                {evidence.items.map((item, index) => <div key={`${display(item.item_id ?? item.line_id ?? index)}-${index}`} className="rounded-lg border p-3"><FieldGrid values={item} /></div>)}
              </div>
            ) : <p className="text-sm text-muted-foreground">Sipariş satırı yok.</p>}
          </Section>
          {evidence.findings.length > 0 && (
            <Section title="İnceleme sinyalleri">
              <ul className="flex flex-col gap-2">
                {evidence.findings.map((finding) => <li key={finding.code} className="rounded-lg border p-3"><h3 className="font-medium">{finding.title}</h3><p className="mt-1 text-sm text-muted-foreground">{finding.meaning}</p></li>)}
              </ul>
            </Section>
          )}
          {evidence.limitations.length > 0 && (
            <Section title="Sınırlar">
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{evidence.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
            </Section>
          )}
        </div>
      )}
    </Loadable>
  )
}

function BlindedSampleSection() {
  const sample = useApi<BlindedSample>('/api/sales-real/review-sample')
  const [selected, setSelected] = useState('')
  const evidence = useApi<BlindedEvidence>(selected ? `/api/sales-real/review-sample/${encodeURIComponent(selected)}/evidence` : null)
  return (
    <Section title="Bağımsız kör uzman örneklemi" description="Aday ve kuyruk dışı siparişlerden alınan örnek; inceleyiciye model puanı veya adaylık bilgisi gösterilmez.">
      <Loadable state={sample} rows={3}>
        {(data) => (
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm text-muted-foreground">{formatInteger(data.total)} örnek · analiz <code>{data.analysis_id}</code></span>
              <Select value={selected} onValueChange={setSelected}>
                <SelectTrigger size="sm" className="min-w-64" aria-label="Kör örnek siparişi"><SelectValue placeholder="Sipariş seçin" /></SelectTrigger>
                <SelectContent>{data.items.map((item) => <SelectItem key={item.document_id} value={item.document_id}>Sipariş {item.document_id} · {item.partition}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            {selected && <Loadable state={evidence} rows={4}>
              {(packet) => (
                <div className="flex flex-col gap-4">
                  <Alert>
                    <AlertTitle>Kör kaynak kanıtı</AlertTitle>
                    <AlertDescription>Model puanı, adaylık durumu ve örnekleme tabakası bu pakette yer almaz. Veri kümesi doğrulanmış hile etiketleri sağlamaz.</AlertDescription>
                  </Alert>
                  <div className="grid gap-4 lg:grid-cols-2">
                    <Section title="Sipariş özeti"><FieldGrid values={{ document_id: packet.document_id, ...packet.header }} /></Section>
                    <div className="flex flex-col gap-4">
                      <Section title="Müşteri"><FieldGrid values={packet.customer ?? {}} /></Section>
                      <Section title="Adres"><FieldGrid values={packet.address ?? {}} /></Section>
                    </div>
                  </div>
                  <Section title={`Sipariş satırları · ${formatInteger(packet.item_total)} toplam`} description={packet.item_total > packet.items.length ? `İlk ${formatInteger(packet.item_limit)} satır gösteriliyor.` : undefined}>
                    <div className="flex flex-col gap-3">{packet.items.map((item, index) => <div key={`${display(item.ID ?? index)}-${index}`} className="rounded-lg border p-3"><FieldGrid values={item} /></div>)}</div>
                  </Section>
                  {packet.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{packet.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
                </div>
              )}
            </Loadable>}
          </div>
        )}
      </Loadable>
    </Section>
  )
}

export function SalesRealPage() {
  const meta = useApi<SalesMeta>('/api/sales-real/meta')
  const [channel, setChannel] = useState<Channel>('all')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search)
      setPage(1)
      setSelected(null)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const params = new URLSearchParams({ channel, q: query, page: String(page), page_size: String(PAGE_SIZE) })
  const candidates = useApi<SalesCandidatePage>(`/api/sales-real/candidates?${params}`)

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Gerçek satış · sipariş akışları" description="SAP'ın anonimleştirilmiş satış ERP tabloları. Bu analiz muhasebe modelinden ayrı eğitilir ve değerlendirilir." />
      <Loadable state={meta} rows={4}>
        {(data) => (
          <div className="flex flex-col gap-4">
            <Alert>
              <AlertTitle>Gerçek hile etiketleri yok</AlertTitle>
              <AlertDescription>Hile precision/recall ölçülmedi; sıralama ve bileşenler yalnız uzman incelemesine yön veren sinyallerdir.</AlertDescription>
            </Alert>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <StatTile label="Sipariş" value={formatInteger(data.population.orders)} />
              <StatTile label="Sipariş satırı" value={formatInteger(data.population.items)} />
              <StatTile label="Müşteri" value={formatInteger(data.population.customers)} />
              <StatTile label="Adres" value={formatInteger(data.population.addresses)} />
              <StatTile label="İnceleme adayı" value={formatInteger(data.candidate_count)} />
            </div>
            <Section title={data.dataset.name} description={data.dataset.description}>
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
                <span>Lisans: {data.dataset.license}</span>
                <span>Kaynak doğrulandı: {data.source_integrity_verified ? 'Evet' : 'Hayır'}</span>
                <span className="break-all">Analiz: <code>{data.analysis_id}</code></span>
                <a className="inline-flex items-center gap-1 underline underline-offset-4" href={data.dataset.source_url} target="_blank" rel="noreferrer">Kaynağı aç <ExternalLink className="size-3.5" /></a>
                <a className="inline-flex items-center gap-1 underline underline-offset-4" href="/api/sales-real/export.csv" download><Download className="size-3.5" /> CSV indir</a>
                <a className="inline-flex items-center gap-1 underline underline-offset-4" href="/api/sales-real/report.md" target="_blank" rel="noreferrer">Raporu aç <ExternalLink className="size-3.5" /></a>
              </div>
              <div className="mt-4 grid gap-5 lg:grid-cols-2">
                <div>
                  <h3 className="mb-2 text-sm font-semibold">Dedektör eşikleri</h3>
                  <ul className="flex flex-col gap-1 text-sm">{data.detectors.map((detector) => <li key={detector.key} className="flex justify-between gap-3 border-b py-1"><span>{detector.name}</span><span className="tabular">{detector.threshold === null ? 'Koşul' : formatScore(detector.threshold)}</span></li>)}</ul>
                </div>
                <div>
                  <h3 className="mb-2 text-sm font-semibold">Zaman bölümleri</h3>
                  <ul className="flex flex-col gap-1 text-sm">{data.partitions.map((partition) => <li key={partition.name} className="grid grid-cols-[1fr_auto_auto] gap-3 border-b py-1"><span>{partition.name} · {formatDateTime(partition.start)}–{formatDateTime(partition.end)}</span><span className="tabular">{formatInteger(partition.orders)} sipariş</span><span className="tabular">{formatInteger(partition.candidates)} aday</span></li>)}</ul>
                </div>
              </div>
              {data.limitations.length > 0 && <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
            </Section>
          </div>
        )}
      </Loadable>
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,1.1fr)]">
        <Section title="Sipariş inceleme kuyruğu" description="Tam siparişler skor ve sinyal kanalına göre sayfalanır." action={
          <div className="flex flex-wrap gap-2">
            <Select value={channel} onValueChange={(value) => { setChannel(value as Channel); setPage(1); setSelected(null) }}>
              <SelectTrigger size="sm" aria-label="Gerçek satış kanalı"><SelectValue /></SelectTrigger>
              <SelectContent>{CHANNELS.map((item) => <SelectItem key={item.key} value={item.key}>{item.name}</SelectItem>)}</SelectContent>
            </Select>
            <Input className="h-8 w-48" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Sipariş veya müşteri ara" aria-label="Gerçek satışta ara" />
          </div>
        }>
          <Loadable state={candidates} rows={6}>
            {(result) => (
              <>
                <p className="mb-3 text-sm text-muted-foreground">{formatInteger(result.total)} sipariş</p>
                <div className="flex flex-col gap-2">
                  {result.items.map((item) => (
                    <button key={item.document_id} type="button" onClick={() => setSelected(item.document_id)} aria-pressed={selected === item.document_id} className={`grid w-full gap-2 rounded-lg border p-3 text-left hover:bg-muted/60 sm:grid-cols-[1fr_auto] ${selected === item.document_id ? 'border-primary bg-muted/50' : ''}`}>
                      <span className="min-w-0"><span className="block truncate font-medium">Sipariş {item.document_id}</span><span className="mt-1 block text-xs text-muted-foreground">{formatDateTime(item.created)} · müşteri {item.customer_id} · {formatInteger(item.item_count)} satır · {item.partition}</span><span className="mt-1 block text-xs text-muted-foreground">{item.channels.join(' · ')}</span></span>
                      <span className="self-center text-sm tabular">Sıralama sinyali {formatNumber(item.score)}</span>
                    </button>
                  ))}
                  {!result.items.length && <p className="py-6 text-center text-sm text-muted-foreground">Bu filtrelerle sipariş bulunamadı.</p>}
                </div>
                <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(nextPage) => { setPage(nextPage); setSelected(null) }} />
              </>
            )}
          </Loadable>
        </Section>
        <Section title={selected ? `Kanıt · ${selected}` : 'Sipariş kanıtı'}>
          <SalesEvidencePanel documentId={selected} detectors={meta.data?.detectors ?? []} />
        </Section>
      </div>
      <RecognitionReview domain="sales" entityLabel="SALT sipariş numarası" />
      <BlindedSampleSection />
    </div>
  )
}
