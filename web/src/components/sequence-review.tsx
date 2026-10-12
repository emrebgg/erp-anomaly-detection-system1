import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'

import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Input } from '@/components/ui/input'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatNumber } from '@/lib/format'

interface SequenceReport {
  total_cases: number
  real_precision: null
  real_recall: null
  workload_by_split: Record<string, { cases: number; sequence_candidates: number; cohort_candidates: number; either_candidates: number }>
  queue_comparison: { baseline: number; new_union: number; overlap: number; new_only: number; baseline_only: number }
  limitations: string[]
}

interface SequenceCandidate {
  case_id: string
  purchase_document: string | number
  sequence_score: number
  cohort_score: number
  channels: string[]
  partition: string
}

interface SequenceCandidatePage {
  items: SequenceCandidate[]
  total: number
  page: number
  page_size: number
}

interface SequenceEvidence {
  case_id: string
  purchase_document: string | number
  process_category: string
  event_trace: Record<string, unknown>[]
  sequence_score: number
  cohort_score: number
  channels: string[]
  limitations: string[]
  fraud_confirmed: false
  legal_violation_confirmed: false
  analysis_id: string
}

const PAGE_SIZE = 20

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(display).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function EventFields({ value }: { value: Record<string, unknown> }) {
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {Object.entries(value).map(([key, field]) => (
        <div key={key} className="min-w-0 border-b py-2 text-sm">
          <dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt>
          <dd className="break-words font-medium">{display(field)}</dd>
        </div>
      ))}
    </dl>
  )
}

function SequenceEvidencePanel({ caseId }: { caseId: string | null }) {
  const state = useApi<SequenceEvidence>(caseId ? `/api/real-data/sequence-candidates/${encodeURIComponent(caseId)}/evidence` : null)
  if (!caseId) return <p className="text-sm text-muted-foreground">Yeni süreç adayı seçildiğinde kaynak olay izi burada gösterilir.</p>
  return (
    <Loadable state={state} rows={4}>
      {(packet) => (
        <div className="flex flex-col gap-4">
          <Alert>
            <AlertTitle>Etiketsiz süreç adayı</AlertTitle>
            <AlertDescription>Bu ek dedektörler gerçek hile precision/recall ölçmez. Aday sinyali doğrulanmış hile veya hukuki ihlal değildir.</AlertDescription>
          </Alert>
          <a className="inline-flex w-fit items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted"
            href={`/api/real-data/sequence-candidates/${encodeURIComponent(packet.case_id)}/evidence`}
            download={`surec-adayi-kanit-${encodeURIComponent(packet.case_id)}.json`}>
            <Download className="size-4" /> Kaynak olay izini JSON indir
          </a>
          <div className="grid gap-3 sm:grid-cols-2">
            <StatTile label="Belge" value={String(packet.purchase_document)} />
            <StatTile label="Süreç kategorisi" value={packet.process_category} />
            <StatTile label="Süreç skoru" value={formatNumber(packet.sequence_score)} />
            <StatTile label="Benzer grup skoru" value={formatNumber(packet.cohort_score)} />
          </div>
          <p className="text-xs text-muted-foreground">Sinyal kanalları: {packet.channels.join(' · ')} · analiz <code>{packet.analysis_id}</code></p>
          {packet.event_trace.length ? (
            <ol className="flex flex-col gap-2">
              {packet.event_trace.map((event, index) => <li key={`${display(event.timestamp)}-${index}`} className="rounded-lg border p-3"><EventFields value={event} /></li>)}
            </ol>
          ) : <p className="text-sm text-muted-foreground">Kaynak olay izi bulunmuyor.</p>}
          {packet.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{packet.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
        </div>
      )}
    </Loadable>
  )
}

export function SequenceReview() {
  const report = useApi<SequenceReport>('/api/real-data/sequence-report')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search)
      setPage(1)
      setSelected(null)
    }, 250)
    return () => clearTimeout(timer)
  }, [search])

  const params = new URLSearchParams({ q: query, page: String(page), page_size: String(PAGE_SIZE) })
  const candidates = useApi<SequenceCandidatePage>(`/api/real-data/sequence-candidates?${params}`)

  return (
    <Section title="Ek süreç dedektörleri" description="BPI 2019 üzerinde ayrı geliştirilen sıralama kuyruğu; mevcut aday kuyruğunu veya kör örneklemi değiştirmez.">
      <div className="flex flex-col gap-5">
        <Alert>
          <AlertTitle>Gerçek hile etiketi yok</AlertTitle>
          <AlertDescription>Bu sonuçlar etiketlenmemiş satın alma kayıtlarındaki süreç sinyalleridir. Precision/recall ölçülmedi ve adaylık hile doğrulaması değildir.</AlertDescription>
        </Alert>
        <Loadable state={report} rows={4}>
          {(data) => (
            <div className="flex flex-col gap-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <StatTile label="İncelenen vakalar" value={formatInteger(data.total_cases)} />
                <StatTile label="Önceki aday kuyruğu" value={formatInteger(data.queue_comparison.baseline)} />
                <StatTile label="Yeni süreç kuyruğu" value={formatInteger(data.queue_comparison.new_union)} />
                <StatTile label="İki kuyrukta ortak" value={formatInteger(data.queue_comparison.overlap)} />
                <StatTile label="Yeni kuyruğun ekledikleri" value={formatInteger(data.queue_comparison.new_only)} />
              </div>
              <p className="text-xs text-muted-foreground">Önceki kuyrukta olup yeni kuyrukta olmayan: {formatInteger(data.queue_comparison.baseline_only)}. Karşılaştırma kuyruk kapsamıdır; doğruluk ölçümü değildir.</p>
              <Section title="Zamana göre iş yükü" description="Aday sayıları, etiketli performans metriği değildir.">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[38rem] text-left text-sm">
                    <thead><tr className="border-b text-xs text-muted-foreground"><th className="py-2 pr-3">Bölüm</th><th className="py-2 px-3 text-right">Vaka</th><th className="py-2 px-3 text-right">Süreç</th><th className="py-2 px-3 text-right">Benzer grup</th><th className="py-2 pl-3 text-right">Herhangi biri</th></tr></thead>
                    <tbody>{Object.entries(data.workload_by_split).map(([split, values]) => <tr key={split} className="border-b"><th className="py-2 pr-3 font-medium">{split}</th><td className="py-2 px-3 text-right tabular">{formatInteger(values.cases)}</td><td className="py-2 px-3 text-right tabular">{formatInteger(values.sequence_candidates)}</td><td className="py-2 px-3 text-right tabular">{formatInteger(values.cohort_candidates)}</td><td className="py-2 pl-3 text-right tabular">{formatInteger(values.either_candidates)}</td></tr>)}</tbody>
                  </table>
                </div>
              </Section>
              {data.limitations.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
            </div>
          )}
        </Loadable>
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,1.1fr)]">
          <Section title="Ek süreç adayları" description="Yeni sıralama kanalından seçilen vakalar." action={<Input className="h-8 w-52" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Belge veya vaka ara" aria-label="Ek süreç adaylarında ara" />}>
            <Loadable state={candidates} rows={5}>
              {(result) => (
                <>
                  <p className="mb-3 text-sm text-muted-foreground">{formatInteger(result.total)} aday</p>
                  <div className="flex flex-col gap-2">
                    {result.items.map((item) => <button key={item.case_id} type="button" onClick={() => setSelected(item.case_id)} aria-pressed={selected === item.case_id} className={`grid w-full gap-2 rounded-lg border p-3 text-left hover:bg-muted/60 sm:grid-cols-[1fr_auto] ${selected === item.case_id ? 'border-primary bg-muted/50' : ''}`}>
                      <span className="min-w-0"><span className="block truncate font-medium">Belge {item.purchase_document} · vaka {item.case_id}</span><span className="mt-1 block text-xs text-muted-foreground">{item.partition} · {item.channels.join(' · ')}</span></span>
                      <span className="self-center text-xs tabular">Süreç {formatNumber(item.sequence_score)} · grup {formatNumber(item.cohort_score)}</span>
                    </button>)}
                    {!result.items.length && <p className="py-6 text-center text-sm text-muted-foreground">Bu aramada aday bulunamadı.</p>}
                  </div>
                  <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(nextPage) => { setPage(nextPage); setSelected(null) }} />
                </>
              )}
            </Loadable>
          </Section>
          <Section title={selected ? `Ek süreç kanıtı · ${selected}` : 'Ek süreç kanıtı'}><SequenceEvidencePanel caseId={selected} /></Section>
        </div>
      </div>
    </Section>
  )
}
