import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { BroadReview } from '@/components/broad-review'
import { RecognitionReview } from '@/components/recognition-review'
import { SequenceReview } from '@/components/sequence-review'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import type { BlindedEvidence, RealCandidate, RealCandidatesPage, RealDataSummary, RealEvidence, RealReviewSample } from '@/lib/api'
import { formatInteger, formatNumber } from '@/lib/format'

const PAGE_SIZE = 20

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(display).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function title(key: string): string {
  return key.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toLocaleUpperCase('tr-TR'))
}

function DataGrid({ values, omit = [] }: { values: Record<string, unknown>; omit?: string[] }) {
  const items = Object.entries(values).filter(([key, value]) => !omit.includes(key) && value !== undefined)
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {items.map(([key, value]) => (
        <div key={key} className="min-w-0 border-b py-2 text-sm">
          <dt className="text-xs text-muted-foreground">{title(key)}</dt>
          <dd className="break-words font-medium">{display(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function CandidateCard({ candidate, selected, onSelect }: { candidate: RealCandidate; selected: boolean; onSelect: () => void }) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      className={`grid w-full gap-2 rounded-lg border p-3 text-left transition-colors hover:bg-muted/60 sm:grid-cols-[1fr_auto] ${selected ? 'border-primary bg-muted/50' : ''}`}
    >
      <span className="min-w-0">
        <span className="block truncate font-medium">Belge {candidate.purchase_document} · {candidate.vendor}</span>
        <span className="mt-1 block text-xs text-muted-foreground">{candidate.process_category} · {candidate.spend_area}</span>
        <span className="mt-1 block text-xs text-muted-foreground">{candidate.finding_types.join(' · ') || 'Yapı adayı'}</span>
      </span>
      <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs sm:justify-end">
        <span className="rounded bg-muted px-2 py-1">{candidate.statistical_candidate ? 'İstatistiksel aday' : 'Süreç adayı'}</span>
        <span>{candidate.control_count} kontrol sinyali</span>
        <span>{candidate.isolation_forest_percentile === null ? '–' : `Yüzdelik ${formatNumber(candidate.isolation_forest_percentile)}`}</span>
      </span>
    </button>
  )
}

function EvidencePanel({ caseId }: { caseId: string | null }) {
  const state = useApi<RealEvidence>(caseId ? `/api/real-data/candidates/${encodeURIComponent(caseId)}/evidence` : null)
  if (!caseId) return <p className="text-sm text-muted-foreground">Akış izini görmek için soldan bir aday seçin.</p>
  return (
    <Loadable state={state} rows={5}>
      {(evidence) => (
        <div className="flex flex-col gap-4">
          <Alert>
            <AlertTitle>Gerçek satın alma akışı · doğrulanmış hile etiketi yok</AlertTitle>
            <AlertDescription>
              Bu kayıtlar satın alma süreci ve istatistiksel anomali adaylarıdır. Fraud precision/recall hesaplanmadı; aday olmak ihlal veya hile doğrulaması değildir.
              {evidence.currency_note ? ` ${evidence.currency_note}` : ''}
            </AlertDescription>
          </Alert>
          <a
            className="inline-flex w-fit items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted"
            href={`/api/real-data/candidates/${encodeURIComponent(evidence.case_id)}/evidence`}
            download={`gercek-veri-kanit-${encodeURIComponent(evidence.case_id)}.json`}
          >
            <Download className="size-4" /> Kanıt JSON'unu indir
          </a>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Kayıt bağlamı</h3>
            <DataGrid values={{ ...evidence.case_context, case_id: evidence.case_id, purchase_document: evidence.purchase_document, review_status: evidence.review_status }} />
            <p className="mt-2 text-sm text-muted-foreground">Süreç: {evidence.process}</p>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Akış koruması</h3>
            <p className="text-sm leading-relaxed text-muted-foreground">{evidence.flow_guard}</p>
            <p className="mt-2 text-xs text-muted-foreground">{evidence.temporal_order_note}</p>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Olay izi</h3>
            {evidence.event_trace.length === 0 ? <p className="text-sm text-muted-foreground">Bu aday için olay izi bulunmuyor.</p> : (
              <ol className="flex flex-col gap-2">
                {evidence.event_trace.map((event, index) => (
                  <li key={`${display(event.timestamp)}-${index}`} className="rounded-lg border p-3">
                    <p className="mb-1 text-sm font-medium">{display(event.activity ?? event.event ?? event.step ?? `Olay ${index + 1}`)}</p>
                    <DataGrid values={event} />
                  </li>
                ))}
              </ol>
            )}
          </div>
          {evidence.timestamp_tie_groups.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Eşzamanlı olay grupları</h3>
              <ol className="flex flex-col gap-2">{evidence.timestamp_tie_groups.map((group, index) => <li key={index} className="rounded-lg bg-muted/40 p-3"><DataGrid values={group} /></li>)}</ol>
            </div>
          )}
          {evidence.evidence.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Süreç sinyalleri</h3>
              <ol className="flex flex-col gap-2">{evidence.evidence.map((item, index) => <li key={index} className="rounded-lg border p-3"><DataGrid values={item} /></li>)}</ol>
            </div>
          )}
          {Object.keys(evidence.model_scores).length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Model sinyalleri · hile olasılığı değildir</h3>
              <DataGrid values={evidence.model_scores} />
            </div>
          )}
          {evidence.shap.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Açıklayıcı özellik katkıları</h3>
              <ol className="flex flex-col gap-2">{evidence.shap.map((item, index) => <li key={index} className="rounded-lg border p-3"><DataGrid values={item} /></li>)}</ol>
            </div>
          )}
          <div>
            <h3 className="mb-2 text-sm font-semibold">Kaynak ve izlenebilirlik</h3>
            <DataGrid values={{ ...evidence.dataset, labels_available: evidence.labels_available, fraud_confirmed: evidence.fraud_confirmed, legal_violation_confirmed: evidence.legal_violation_confirmed }} />
          </div>
          {evidence.limitations.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Sınırlar</h3>
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{evidence.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
            </div>
          )}
        </div>
      )}
    </Loadable>
  )
}

function BlindedEvidencePanel({ caseId }: { caseId: string | null }) {
  const state = useApi<BlindedEvidence>(caseId ? `/api/real-data/review-sample/${encodeURIComponent(caseId)}/evidence` : null)
  if (!caseId) return <p className="text-sm text-muted-foreground">Kör kanıt paketini görmek için örneklemden bir dosya seçin.</p>
  return (
    <Loadable state={state} rows={4}>
      {(evidence) => (
        <div className="flex flex-col gap-4">
          <Alert>
            <AlertTitle>Kör inceleme paketi · adaylık bilgisi çıkarıldı</AlertTitle>
            <AlertDescription>Bu paket yalnız vaka ve olay akışı bağlamını içerir. Model puanı, adaylık sinyali veya doğrulanmış hile/ihlal etiketi içermez.</AlertDescription>
          </Alert>
          <a
            className="inline-flex w-fit items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted"
            href={`/api/real-data/review-sample/${encodeURIComponent(evidence.case_id)}/evidence`}
            download={`kor-ornek-${encodeURIComponent(evidence.case_id)}.json`}
          >
            <Download className="size-4" /> Kör kanıt JSON'unu indir
          </a>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Vaka bağlamı</h3>
            <DataGrid values={{ ...evidence.process_context, case_id: evidence.case_id, purchase_document: evidence.purchase_document }} />
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Süreç bağlamı</h3>
            <p className="text-sm leading-relaxed text-muted-foreground">{evidence.flow_context}</p>
            <p className="mt-2 text-xs text-muted-foreground">{evidence.temporal_order_note}</p>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Olay izi</h3>
            {evidence.event_trace.length === 0 ? <p className="text-sm text-muted-foreground">Bu vakada olay izi bulunmuyor.</p> : (
              <ol className="flex flex-col gap-2">
                {evidence.event_trace.map((event, index) => (
                  <li key={`${display(event.timestamp)}-${index}`} className="rounded-lg border p-3">
                    <p className="mb-1 text-sm font-medium">{display(event.activity ?? event.event ?? event.step ?? `Olay ${index + 1}`)}</p>
                    <DataGrid values={event} />
                  </li>
                ))}
              </ol>
            )}
          </div>
          {evidence.timestamp_tie_groups.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-semibold">Eşzamanlı olay grupları</h3>
              <ol className="flex flex-col gap-2">{evidence.timestamp_tie_groups.map((group, index) => <li key={index} className="rounded-lg bg-muted/40 p-3"><DataGrid values={group} /></li>)}</ol>
            </div>
          )}
          <div>
            <h3 className="mb-2 text-sm font-semibold">Kaynak ve sınırlar</h3>
            <DataGrid values={{ ...evidence.dataset, blinded_review: evidence.blinded_review, labels_available: evidence.labels_available }} />
            {evidence.limitations.length > 0 && <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted-foreground">{evidence.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
          </div>
        </div>
      )}
    </Loadable>
  )
}

export function RealDataPage() {
  const summary = useApi<RealDataSummary>('/api/real-data')
  const [channel, setChannel] = useState('all')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const [selectedSample, setSelectedSample] = useState('')
  const reviewSample = useApi<RealReviewSample>('/api/real-data/review-sample')

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(timer)
  }, [search])

  const params = new URLSearchParams({ q: query, channel, page: String(page), page_size: String(PAGE_SIZE) })
  const candidates = useApi<RealCandidatesPage>(`/api/real-data/candidates?${params}`)

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Gerçek veri · satın alma akışları" description="BPI 2019 satın alma sürecinden gerçek işlem günlüğü. Bu sayfa sentetik ERP muhasebe hilesi deneyinden ayrı tutulur." />
      <Alert>
        <AlertTitle>Etiketsiz kaynak · ek süreç demosu</AlertTitle>
        <AlertDescription>Bu logda doğrulanmış anomali etiketleri yok. Uzman etiketi olmadan buradaki adaylardan precision/recall hesaplanmaz. Ana başarı ölçümü, hazır etiketleri bulunan sentetik fatura/işlem verisindedir. <a className="font-medium underline underline-offset-4" href="/etiketli-faturalar?version=v2#yeni-sentetik-aglar">Etiketli fatura deneyine geç</a></AlertDescription>
      </Alert>
      <Loadable state={summary} rows={3}>
        {(data) => (
          <div className="flex flex-col gap-4">
            <Alert>
              <AlertTitle>Hile doğrulaması yapılmadı</AlertTitle>
              <AlertDescription>{data.interpretation} Hile precision/recall ve doğrulanmış hile sayısı bilinmiyor; adaylar inceleme yönlendirmesidir.</AlertDescription>
            </Alert>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <StatTile label="İnceleme adayı" value={formatInteger(data.candidate_count)} />
              <StatTile label="Süreç sapması adayı" value={formatInteger(data.process_deviation_candidate_count)} />
              <StatTile label="İstatistiksel aykırı aday" value={formatInteger(data.statistical_outlier_candidate_count)} />
              <StatTile label="Gerçek hile precision" value="Ölçülmedi" hint="Etiket yok" />
              <StatTile label="Gerçek hile recall" value="Ölçülmedi" hint="Etiket yok" />
            </div>
            <Section title="Veri kaynağı ve bütünlük" description="Kaynak atfı, lisans ve dosya bütünlüğü bilgileri.">
              <DataGrid values={{ ...data.dataset, ...(data.source_integrity ?? {}) }} />
              {data.analysis_id && <p className="mt-3 text-xs text-muted-foreground">Analiz kimliği: <code>{data.analysis_id}</code></p>}
              {data.limitations && <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
              <div className="mt-4 flex flex-wrap gap-2">
                <a className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted" href="/api/files/real-data-expert-sample.csv" download>
                  <Download className="size-4" /> Uzman örneklem CSV'si
                </a>
                <a className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted" href="/api/files/real-data-expert-protocol.json" download>
                  <Download className="size-4" /> Örnekleme protokolü
                </a>
              </div>
            </Section>
          </div>
        )}
      </Loadable>
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,1.15fr)]">
        <Section title="İnceleme adayları" description="Süreç kontrolleri ve istatistiksel anomali adayları; hiçbiri doğrulanmış hile değildir." action={
          <div className="flex flex-wrap gap-2">
            <Select value={channel} onValueChange={(value) => { setChannel(value); setPage(1); setSelected(null) }}>
              <SelectTrigger size="sm" aria-label="Aday kanalı"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="all">Tüm kanallar</SelectItem><SelectItem value="process">Süreç</SelectItem><SelectItem value="statistical">İstatistiksel</SelectItem></SelectContent>
            </Select>
            <Input className="h-8 w-48" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Belge veya tedarikçi ara" aria-label="Gerçek veri adaylarında ara" />
          </div>
        }>
          <Loadable state={candidates} rows={6}>
            {(result) => (
              <>
                <p className="mb-3 text-sm text-muted-foreground">{formatInteger(result.total)} aday</p>
                <div className="flex flex-col gap-2">
                  {result.candidates.map((candidate) => <CandidateCard key={candidate.case_id} candidate={candidate} selected={selected === candidate.case_id} onSelect={() => setSelected(candidate.case_id)} />)}
                  {result.candidates.length === 0 && <p className="py-6 text-center text-sm text-muted-foreground">Bu filtrelerle aday bulunamadı.</p>}
                </div>
                <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={setPage} />
              </>
            )}
          </Loadable>
        </Section>
        <Section title={selected ? `Akış izi · ${selected}` : 'Aday kanıtı'}>
          <EvidencePanel caseId={selected} />
        </Section>
      </div>
      <SequenceReview />
      <BroadReview />
      <RecognitionReview domain="procurement" entityLabel="BPI vaka kimliği" />
      <Section
        title="Bağımsız uzman örneklemi"
        description="Kör vaka listesi; örnekleme CSV'si ve protokol indirme bağlantıları kaynak bölümünde yer alır. Bu örneklem ayrı tutulur ve aday puanları gösterilmez."
      >
        <Loadable state={reviewSample} rows={3}>
          {(sample) => (
            <div className="flex flex-col gap-4">
              <p className="text-sm text-muted-foreground">
                {formatInteger(sample.total)} vaka · analiz kimliği <code>{sample.analysis_id}</code>. Araştırmacı CSV'si örnekleme ağırlıklarını içerir; bu kör listede etiket veya model puanı yoktur.
              </p>
              <Select value={selectedSample} onValueChange={setSelectedSample}>
                <SelectTrigger className="w-full sm:max-w-xl" aria-label="Bağımsız uzman örneklemi vakası">
                  <SelectValue placeholder="İncelenecek kör vakayı seçin" />
                </SelectTrigger>
                <SelectContent>
                  {sample.items.map((item) => (
                    <SelectItem key={item.case_id} value={item.case_id}>
                      {item.purchase_document} · {item.process_category} · {item.case_id}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <BlindedEvidencePanel caseId={selectedSample || null} />
            </div>
          )}
        </Loadable>
      </Section>
    </div>
  )
}
