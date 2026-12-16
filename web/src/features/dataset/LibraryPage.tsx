import { useDeferredValue, useMemo, useRef, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowRight,
  Check,
  Database,
  Download,
  ExternalLink,
  Play,
  Search,
  Sparkles,
  Square,
} from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import {
  libraryApi,
  type LibraryDetail,
  type CoverageStep,
  type LibraryReport,
} from '@/lib/api/library'
import { errorMessage } from '@/lib/api/client'
import { saveJson, downloadUrl } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { ModelSensitivity } from './ModelSensitivity'

const steps = [
  ['preparation', 'Veri'],
  ['rules', 'Kural'],
  ['ml', 'ML'],
  ['process', 'Süreç'],
  ['rag', 'RAG'],
  ['llm', 'LLM'],
] as const
const kind: Record<string, string> = {
  real_public: 'Gerçek kaynak',
  synthetic_publisher: 'Yayıncı sentetik',
  simulation: 'Simülasyon',
  developer_synthetic: 'Geliştirici kontrolü',
}
const origin: Record<string, string> = {
  rule: 'Kural',
  workflow_rule: 'İş akışı kuralı',
  machine_learning: 'Makine öğrenmesi',
  process_mining: 'Süreç madenciliği',
}
const status: Record<string, string> = {
  review_candidate: 'İnceleme adayı',
  no_signal: 'İşaret yok',
  insufficient_evidence: 'Kanıt yetersiz',
}
const readable = (value: unknown): string =>
  typeof value === 'string' ? value : (JSON.stringify(value, null, 2) ?? '—')

const percent = (value: string | null | undefined) =>
  value == null ? '—' : `%${fmt.num(Number(value) * 100)}`

const historyPageSize = 5

function Quality({ report, archived }: { report: LibraryReport; archived: boolean }) {
  const value = report.evaluation
  if (!value) return null
  const baseline = report.model.baseline?.evaluation
  const rows = [
    ...(baseline ? [{ name: 'Etiketsiz Isolation Forest · aynı bölüm', metrics: baseline }] : []),
    { name: `${report.model.method ?? 'ML'} · gösterilen kararlar`, metrics: value },
  ]
  return (
    <section className="mt-4 space-y-3 border-t border-line pt-4" aria-label="Ayrı değerlendirme performansı">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-bold text-ink">Ayrı değerlendirme · precision ve recall birlikte</h4>
        <Badge tone={value.target_precision_recall_80_met ? 'good' : 'warning'}>
          {value.target_precision_recall_80_met
            ? 'Precision / recall %80 hedefi sağlandı'
            : 'Precision / recall %80 hedefi doğrulanmadı'}
        </Badge>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs" aria-label="Model ve taban karşılaştırması">
          <thead>
            <tr className="text-muted">
              <th className="py-2 pr-4">Model</th>
              <th className="px-2">Precision</th>
              <th className="px-2">Recall</th>
              <th className="px-2">F1</th>
              <th className="px-2">Average precision</th>
              <th className="px-2">Yanlış pozitif oranı</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ name, metrics }, i) => (
              <tr
                key={name}
                className={cn(
                  'border-t border-line',
                  i === rows.length - 1 && 'bg-brass-soft/40 font-semibold',
                )}
              >
                <th className="py-3 pr-4 font-medium">{name}</th>
                {[
                  metrics.precision,
                  metrics.recall,
                  metrics.f1,
                  metrics.average_precision,
                  metrics.false_positive_rate,
                ].map((n, j) => (
                  <td key={j} className="tnum whitespace-nowrap px-2">
                    {percent(n)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="tnum text-xs text-ink-2">
        TP {fmt.num(value.tp)} · FP {fmt.num(value.fp)} · FN {fmt.num(value.fn)} · TN {fmt.num(value.tn)}.{' '}
        {fmt.num(value.positive_support ?? value.tp + value.fn)} pozitif /{' '}
        {fmt.num(value.negative_support ?? value.tn + value.fp)} negatif etiketli değerlendirme kaydı.
      </p>
      {(value.positive_support ?? value.tp + value.fn) < 20 && (
        <p className="text-xs font-semibold text-warning">
          Az pozitif örnek: yüksek görünen oran hassastır; güçlü başarı iddiası yapılmaz.
        </p>
      )}
      <p className="text-xs leading-relaxed text-muted">
        {report.model.labels_used_for_training
          ? 'Denetimli model: öğrenme etiketleri hedef olarak kullanıldı. Model ve eşik yalnız ayrı doğrulamada seçildi; değerlendirme etiketi seçime katılmadı.'
          : 'Etiketsiz model: etiketler öğrenme ve eşikte kullanılmadı.'}{' '}
        Sayılar yalnız ML kararları içindir; kural/süreç adaylarının toplamı değildir. Görülmüş kaynaklarda
        geliştirme ölçümü; kör test, gerçek kurum veya hukuk doğruluğu değildir.
      </p>
      {report.model.partition_group_counts && (
        <p className="text-xs text-muted">
          Ayrı tutulan bölüm grupları: {fmt.num(report.model.partition_group_counts.train ?? 0)} öğrenme /{' '}
          {fmt.num(report.model.partition_group_counts.calibration ?? 0)} doğrulama /{' '}
          {fmt.num(report.model.partition_group_counts.evaluation ?? 0)} değerlendirme.{' '}
          {report.model.split === 'whole_template_and_business_components' &&
            'SAP senaryo klonları ve ortak iş kayıtları birlikte tutuldu.'}
        </p>
      )}
      {!archived && (
        <Button asChild size="sm" variant="ghost" className="h-auto min-h-8 max-w-full whitespace-normal py-1.5 text-left">
          <Link to={`/model-basarimi?kaynak=${encodeURIComponent(report.dataset_id)}`}>
            Doğruluk, hatalı kararlar ve tüm modeller <ArrowRight />
          </Link>
        </Button>
      )}
    </section>
  )
}

function Step({ value }: { value?: CoverageStep }) {
  if (!value) return <span className="text-[0.625rem] text-muted">Bekliyor</span>
  const good = ['completed', 'trained', 'native_historical_model', 'evaluated'].includes(value.state)
  const available = ['available_on_selected_case', 'executed_for_selected_case'].includes(value.state)
  const label = good
    ? 'Çalıştı'
    : available
      ? 'Seçilende'
      : value.state === 'not_requested'
        ? 'Çağrılmadı'
        : value.state === 'scope_abstention'
          ? 'Kapsam dışı'
          : value.state === 'not_applicable'
            ? 'Veride yok'
            : value.state === 'insufficient_reference' || value.state === 'native_process_only'
              ? 'Geçmiş yok'
              : value.state === 'failed'
                ? 'Başarısız'
                : value.state === 'described_only'
                  ? 'Akış özeti'
                  : 'Yetersiz veri'
  return (
    <span
      title={value.reason ?? value.state}
      className={cn(
        'inline-flex items-center gap-1 whitespace-nowrap text-[0.625rem] font-semibold',
        good ? 'text-good' : available ? 'text-brass' : 'text-muted',
      )}
    >
      {good && <Check className="size-3" />}
      {label}
    </span>
  )
}

function SourceFlow({ value }: { value?: CoverageStep }) {
  if (!value?.transitions?.length) return null
  return (
    <section className="rounded-lg border border-line p-4" aria-label="Kaynak süreç akışı">
      <h3 className="text-sm font-bold text-ink">Gerçek ilan akışı · {fmt.num(value.source_events ?? 0)} kaynak olayı</h3>
      <p className="mt-2 text-xs leading-relaxed text-muted">{value.reason} Satırlar bağımsız ihale sayısı değildir. Gösterilen süre aralığı kaynak gözlemidir; yasal süre sınırı değildir.</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[520px] text-left text-xs">
          <thead><tr className="border-b border-line text-muted"><th className="py-2">Ülke</th><th>Gözlenen geçiş</th><th>Kaynak satırı</th><th>Gün aralığı</th><th>Ayrı referans grubu</th></tr></thead>
          <tbody>{value.transitions.map((t, i) => <tr key={i} className="border-b border-line/50"><td className="py-2">{t.stratum.at(-1)}</td><td>{t.from} → {t.to}</td><td>{fmt.num(t.source_rows)}</td><td>{t.min_days}–{t.max_days}</td><td>{t.calibration_groups}</td></tr>)}</tbody>
        </table>
      </div>
    </section>
  )
}

function Evidence({
  detail,
  onExplain,
  busy,
  archived,
}: {
  detail: LibraryDetail
  onExplain: () => void
  busy: boolean
  archived: boolean
}) {
  const candidates = detail.row.findings.filter((f) => f.status === 'review_candidate')
  const explanation = detail.explanation
  const failure = detail.latest_explanation_failure_code || (explanation?.state === 'failed' && explanation.failure_code)
  return (
    <article className="min-w-0 space-y-5 p-4 sm:p-6" aria-label="Veri kütüphanesi kayıt kanıtı">
      <header>
        <p className="eyebrow break-all">Kaynak kayıt · {detail.case.id}</p>
        <h3 className="mt-2 text-lg font-bold text-ink">{status[detail.row.status] ?? detail.row.status}</h3>
        <p className="mt-2 text-xs text-muted">
          {detail.row.model_scored
            ? 'Ayrılmış değerlendirme grubunda model tarafından puanlandı.'
            : 'Bu kayıt için model puanı üretilmedi; kural/iş akışı kapsamı aşağıda.'}
        </p>
      </header>
      {detail.row.findings.map((f) => (
        <section
          key={f.id}
          className="space-y-3 rounded-lg border border-line p-4"
          aria-label="Kayıt bulgusu"
        >
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={f.status === 'review_candidate' ? 'serious' : 'warning'}>
              {origin[f.origin] ?? f.origin}
            </Badge>
            <h4 className="text-sm font-bold text-ink">{f.title}</h4>
          </div>
          {f.expected && (
            <p className="text-xs leading-relaxed text-muted">
              <strong>Karşılaştırma:</strong> {f.expected}
            </p>
          )}
          <p className="break-words text-sm leading-relaxed text-ink-2">{f.observation}</p>
          {!!f.facts?.length && (
            <dl className="grid gap-2 sm:grid-cols-2">
              {f.facts.map((fact, i) => (
                <div key={i} className="min-w-0 rounded-md bg-surface-2 px-3 py-2">
                  <dt className="text-xs text-muted">{fact.label}</dt>
                  <dd className="mt-1 break-words font-mono text-xs text-ink">{readable(fact.value)}</dd>
                </div>
              ))}
            </dl>
          )}
          <div className="border-l-2 border-brass pl-3">
            <p className="text-xs font-bold text-ink">Neden inceleme adayı?</p>
            <p className="mt-1 break-words text-xs leading-relaxed text-ink-2">{f.explanation}</p>
            {f.alternative && <p className="mt-2 text-xs leading-relaxed text-muted">{f.alternative}</p>}
          </div>
          <ModelSensitivity value={f.local_sensitivity} />
          {!!f.evidence_ids.length && (
            <p className="break-all font-mono text-[0.625rem] text-muted">
              Dayanak: {f.evidence_ids.slice(0, 8).join(' · ')}
              {f.evidence_ids.length > 8 ? ` · ${f.evidence_ids.length - 8} ek kayıt` : ''}
            </p>
          )}
        </section>
      ))}
      {!detail.row.findings.length && (
        <Notice tone="info" title="Bu kayıtta işaret yok">
          Uygulanan kontrollerde işaret oluşmadı. Bu sonuç normal işlem veya hukuki uygunluk onayı değildir.
        </Notice>
      )}
      {!!detail.native_result?.evidence?.length && (
        <section className="rounded-lg border border-line p-4" aria-label="Kanıtın özgün kayıt bağlantısı">
          <h4 className="text-sm font-bold text-ink">Kanıtın özgün kayıt bağlantısı</h4>
          <p className="mt-2 text-xs text-muted">Bulgudaki kanıt kimliğini, yüklenen kaydın kimliği ve alanlarıyla eşleştirin.</p>
          <div className="mt-3 space-y-2">{detail.native_result.evidence.map((e) => (
            <details key={e.id} className="rounded-md bg-surface-2 p-3 text-xs">
              <summary className="cursor-pointer break-all font-mono text-ink">{e.id} → {e.table} / {e.record.id ?? 'kimlik yok'}</summary>
              <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap break-all text-[0.625rem] text-muted">{JSON.stringify(e.record, null, 2)}</pre>
            </details>
          ))}</div>
        </section>
      )}
      <section
        className="rounded-lg border border-brass/30 bg-brass-soft/30 p-4"
        aria-label="Mevzuat ve RAG sonucu"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="text-sm font-bold text-ink">Mevzuat kapsamı ve RAG</h4>
          <Badge tone={detail.rag.state === 'retrieved' ? 'good' : 'warning'}>
            {detail.rag.state === 'retrieved'
              ? `${detail.rag.matches.length} kaynak parçası`
              : detail.rag.state === 'conditional_context'
                ? `${detail.rag.matches.length} parça · koşullu bağlam`
              : 'Hukuki dayanak kurulamadı'}
          </Badge>
        </div>
        {detail.rag.reason && <p className="mt-3 text-xs leading-relaxed text-muted">{detail.rag.reason}</p>}
        {detail.rag.matches.slice(0, 4).map((source, i) => (
          <div key={i} className="mt-3 border-t border-line pt-3 text-xs">
            <strong className="text-ink">
              #{i} · {readable(source.law ?? source.title ?? source.source_id)} {readable(source.article ?? '')}
            </strong>
            <p className="mt-2 break-words leading-relaxed text-ink-2">
              {readable(
                (source.excerpt as { text?: string } | undefined)?.text ??
                  source.excerpt ??
                  source.text ??
                  source.paraphrase ??
                  'Doğrulanmış kaynak parçası; tam içerik kanıt dosyasında.',
              )}
            </p>
            {typeof source.source_url === 'string' && source.source_url.startsWith('https://') && (
              <a className="mt-2 inline-block text-brass underline underline-offset-2" href={source.source_url} target="_blank" rel="noreferrer">Resmî kaynak</a>
            )}
            {typeof source.edition === 'string' && <p className="mt-2 text-[0.6875rem] text-muted">Kaynak baskısı: {source.edition}</p>}
          </div>
        ))}
        <p className="mt-3 text-[0.6875rem] text-muted">
          Kurum, işlem ve tarih kapıları korunur. Getirilen hüküm kesin ihlal kararı değildir.
        </p>
      </section>
      <section className="rounded-lg border border-line p-4" aria-label="Gerçek yerel model açıklaması">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h4 className="text-sm font-bold text-ink">Yerel modelle kanıta bağlı taslak</h4>
            <p className="mt-1 text-xs text-muted">
              Model gözlemi, koşullu mevzuat ilişkisini ve incelenecek belgeleri yazar. Hesaplanan kanıtlar ayrıca korunur.
            </p>
          </div>
          {!archived && (
            <Button
              size="sm"
              icon={<Sparkles />}
              loading={busy}
              disabled={!candidates.length || busy}
              onClick={onExplain}
            >
              Yerel modelle açıkla
            </Button>
          )}
        </div>
        {!explanation && (
          <p className="mt-3 text-xs text-muted">
            {archived
              ? 'Bu kayıt için saklanmış model gerekçesi yok.'
              : 'Henüz model çağrısı yapılmadı. Yukarıdaki gerekçeler kural ve hesap çıktısıdır. Yerel Ollama gerekir.'}
          </p>
        )}
        {failure && (
          <Notice className="mt-3" tone="warning" title="Son model denemesi kabul edilmedi">
            {failure}. Ham deneme raporda saklandı. {explanation?.state === 'accepted' && 'Önceki kabul edilen taslak aşağıda.'}
          </Notice>
        )}
        {detail.explanation_current === false && explanation?.state === 'accepted' && (
          <Notice className="mt-3" tone="warning" title="Önceki yazım sürümünden kalan taslak">
            Bu gerçek yanıt geçmiş kanıttır; güncel yazım ve dayanak denetimleriyle yeniden üretilmedi.
            {!archived && ' Güncel taslak için yerel modelle tekrar açıklayın.'}
          </Notice>
        )}
        {explanation?.state === 'accepted' && (
          <div className="mt-4 space-y-3">
            <Badge tone="good" className="h-auto min-h-6 max-w-full whitespace-normal py-1">
              Gerçek model yazdı · kaynak bağları doğrulandı
            </Badge>
            {explanation.quantitative_restatement_allowed === false && <p className="text-xs leading-relaxed text-muted">Bu taslak nitel değerlendirmedir. Tutar, tarih ve yüzdeler yukarıdaki hesaplanan olgularda korunur; model sayısal hesabı yeniden yazmaz.</p>}
            {explanation.draft?.map((draft, i) => (
              <div key={i}>
                <h5 className="text-xs font-bold text-ink">{draft.title}</h5>
                <p className="mt-1 text-sm leading-relaxed text-ink-2">{draft.text}</p>
                {draft.legal_context && <p className="mt-3 text-xs leading-relaxed text-ink-2"><strong>Mevzuatla ilişkisi: </strong>{draft.legal_context}</p>}
                {draft.missing_information && <p className="mt-2 text-xs leading-relaxed text-muted"><strong>İncelenecek belgeler: </strong>{draft.missing_information}</p>}
                <p className="mt-2 break-all font-mono text-[0.625rem] text-muted">Kanıt: {draft.evidence_ids.join(' · ')}{draft.source_ids?.length ? ` · Mevzuat parçası: ${draft.source_ids.map((id) => `#${id}`).join(', ')}` : ''}</p>
              </div>
            ))}
            <p className="text-xs text-muted">
              {explanation.elapsed_seconds} saniye · Uzman dil/anlam veya hukuk doğruluğu onayı değildir.
            </p>
          </div>
        )}
      </section>
      {!!detail.case.events?.length && (
        <section>
          <h4 className="text-sm font-bold text-ink">Kaynak olay akışı · {detail.case.events.length} olay</h4>
          <ol className="mt-3 space-y-2">
            {detail.case.events.slice(0, 30).map((event) => (
              <li key={event.id} className="rounded-md border border-line p-3 text-xs">
                <strong className="block text-ink">{event.activity}</strong>
                <time className="mt-1 block text-muted">{event.timestamp}</time>
                <code className="mt-1 block break-all text-[0.625rem] text-muted">{event.record_id}</code>
              </li>
            ))}
          </ol>
          {detail.case.events.length > 30 && (
            <p className="mt-2 text-xs text-muted">İlk 30 olay gösteriliyor; bütün akış kaynak dosyasında.</p>
          )}
        </section>
      )}
      {!!detail.case.learning_context_records?.length && (
        <details className="rounded-md border border-brass/30 p-3">
          <summary className="cursor-pointer text-xs font-semibold text-ink">
            Modelin işlem bağlamı · {fmt.num(detail.case.learning_context_records.length)} kaynak kayıt
          </summary>
          <p className="mt-3 text-xs leading-relaxed text-muted">
            Bakiye, işlem türü ve ödeme/fatura ilişkileri bu tamamlanmış işlem kayıtlarından hesaplanır.
            İleriye yönelik tahmin veya nedensellik açıklaması değildir. Senaryo/işlem kimliği modele
            verilmez.
          </p>
          <pre className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-all text-[0.625rem] leading-relaxed text-muted">
            {JSON.stringify(detail.case.learning_context_records, null, 2)}
          </pre>
        </details>
      )}
      <details className="rounded-md border border-line p-3">
        <summary className="cursor-pointer text-xs font-semibold text-ink">
          Kaynak kaydı, alan değerleri ve tam girdi
        </summary>
        <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-all text-[0.625rem] leading-relaxed text-muted">
          {JSON.stringify(detail.case, null, 2)}
        </pre>
      </details>
    </article>
  )
}

export default function LibraryPage() {
  const [params] = useSearchParams()
  const client = useQueryClient()
  const info = useQuery({
    queryKey: ['dataset-library'],
    queryFn: ({ signal }) => libraryApi.catalog(signal),
    retry: 0,
    refetchOnWindowFocus: false,
  })
  const [selection, setSelection] = useState<string[] | null>(null)
  const [dataset, setDataset] = useState(params.get('kaynak') ?? '')
  const [active, setActive] = useState(params.get('kayit') ?? '')
  const [filter, setFilter] = useState(params.has('kayit') ? 'all' : 'review_candidate')
  const [offset, setOffset] = useState(0)
  const [search, setSearch] = useState(params.get('kayit') ?? '')
  const [archiveId, setArchiveId] = useState<string | null>(null)
  const [historyOffset, setHistoryOffset] = useState(0)
  const archived = archiveId !== null
  const deferredSearch = useDeferredValue(search)
  const resetRecord = () => {
    setDataset('')
    setActive('')
    setOffset(0)
    setSearch('')
  }
  const history = useQuery({
    queryKey: ['library-history', historyOffset],
    queryFn: ({ signal }) => libraryApi.history(historyOffset, historyPageSize, signal),
    enabled: info.isSuccess,
    retry: 0,
  })
  const start = useMutation({
    mutationFn: libraryApi.start,
    onSuccess: (job) => {
      client.setQueryData(['library-run', job.run_id], job)
      void client.invalidateQueries({ queryKey: ['dataset-library'] })
      void client.invalidateQueries({ queryKey: ['library-performance'] })
      resetRecord()
    },
  })
  const liveRunId = start.isPending ? null : (start.data?.run_id ?? info.data?.current_run_id)
  const runId = archiveId ?? liveRunId
  const job = useQuery({
    queryKey: ['library-run', runId],
    queryFn: ({ signal }) => libraryApi.job(runId!, signal),
    enabled: !!runId,
    refetchInterval: (q) => (q.state.data?.status === 'running' ? 800 : false),
    refetchOnWindowFocus: false,
    retry: 1,
  })
  const cancel = useMutation({
    mutationFn: libraryApi.cancel,
    onSuccess: (j) => client.setQueryData(['library-run', j.run_id], j),
  })
  const restorePrevious = useMutation({
    mutationFn: libraryApi.restorePrevious,
    onSuccess: ({ run_id }) => {
      client.setQueryData<NonNullable<typeof info.data>>(['dataset-library'], (old) =>
        old ? { ...old, current_run_id: run_id } : old,
      )
      start.reset()
      setSelection(null)
      resetRecord()
      setFilter('review_candidate')
      void client.invalidateQueries({ queryKey: ['dataset-library'] })
      void client.invalidateQueries({ queryKey: ['library-run', run_id] })
      void client.invalidateQueries({ queryKey: ['library-performance'] })
    },
  })
  const openHistory = useMutation({
    mutationFn: libraryApi.openHistory,
    onSuccess: ({ run_id }) => {
      void client.invalidateQueries({ queryKey: ['library-run', run_id] })
      void client.invalidateQueries({ queryKey: ['library-report', run_id] })
      void client.invalidateQueries({ queryKey: ['library-case', run_id] })
      setArchiveId(run_id)
      if (archiveId !== run_id) {
        resetRecord()
        setFilter('review_candidate')
      }
    },
  })
  const entries = info.data?.datasets ?? []
  const defaults = useMemo(
    () => entries.filter((e) => e.available && e.input_file).map((e) => e.id),
    [entries],
  )
  const selected = (archived ? job.data?.dataset_ids : (selection ?? job.data?.dataset_ids)) ?? defaults
  const running = !archived && (start.isPending || (!job.isError && job.data?.status === 'running'))
  const matching = archived || !selection || JSON.stringify(selection) === JSON.stringify(job.data?.dataset_ids)
  const completed =
    (archived || (!start.isPending && !start.isError)) && !job.isError && matching && job.data?.status === 'completed'
  useEffect(() => {
    if (runId && runId === liveRunId && job.data?.status === 'completed') {
      void client.invalidateQueries({ queryKey: ['library-history'] })
    }
  }, [client, runId, liveRunId, job.data?.status])
  const datasetId = job.data?.datasets.some((d) => d.dataset_id === dataset) ? dataset : job.data?.datasets[0]?.dataset_id || ''
  const report = useQuery({
    queryKey: ['library-report', runId, datasetId, filter, offset, deferredSearch],
    queryFn: ({ signal }) => libraryApi.report(runId!, datasetId, filter, offset, deferredSearch, signal),
    enabled: !!completed && !!datasetId,
    retry: 0,
  })
  const current = report.data?.rows.find((r) => r.case_id === active) ?? report.data?.rows[0]
  const detail = useQuery({
    queryKey: ['library-case', runId, datasetId, current?.case_id],
    queryFn: ({ signal }) => libraryApi.detail(runId!, datasetId, current!.case_id, signal),
    enabled: !!completed && !!current,
    retry: 0,
  })
  const explanation = useMutation({
    mutationFn: (target: { runId: string; datasetId: string; caseId: string; hash: string }) =>
      libraryApi.explain(target.runId, target.datasetId, target.caseId, target.hash),
    onSuccess: (_, target) => Promise.all([
      client.invalidateQueries({ queryKey: ['library-run', target.runId] }),
      client.invalidateQueries({ queryKey: ['library-case', target.runId, target.datasetId, target.caseId] }),
      client.invalidateQueries({ queryKey: ['library-performance'] }),
      client.invalidateQueries({ queryKey: ['library-history'] }),
    ]),
  })
  const download = useMutation({
    mutationFn: () => libraryApi.export(runId!, datasetId),
    onSuccess: (data) => saveJson(data, `${datasetId}-analiz-ve-kanitlar.json`),
  })
  const resultRef = useRef<HTMLElement>(null)
  useEffect(() => {
    if (completed) resultRef.current?.scrollIntoView({ block: 'start', behavior: 'instant' })
  }, [completed, runId])
  const entry = entries.find((e) => e.id === datasetId)
  const choose = (ids: string[]) => {
    setSelection(ids)
    explanation.reset()
    start.reset()
  }
  const explanationForCurrent = explanation.variables?.runId === runId &&
    explanation.variables?.datasetId === datasetId && explanation.variables?.caseId === current?.case_id
  const returnToLive = () => {
    setArchiveId(null)
    setSelection(null)
    resetRecord()
    setFilter('review_candidate')
    openHistory.reset()
  }
  return (
    <Page wide>
      <PageHeader
        eyebrow={
          <>
            <Database className="size-4 text-brass" /> Veri kütüphanesi · Başlık kapsamı
          </>
        }
        title="Çok kaynak. İzlenebilir inceleme."
        lead="Kaynağı seçin; kayıt, kural, öğrenilmiş model, süreç ve mevzuat adımlarını birlikte izleyin. Çalışan adım ile kaynakta bulunmayan bilgi ayrı görünür."
        actions={
          <>
            <Button asChild size="sm"><Link to="/model-basarimi">Model başarımını gör <ArrowRight /></Link></Button>
            {completed && (
              <Button
                size="sm"
                onClick={() => resultRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' })}
              >
                Bulguları aç <ArrowRight />
              </Button>
            )}
            {archived && (
              <Button size="sm" onClick={returnToLive} disabled={openHistory.isPending}>Güncel analize dön</Button>
            )}
            <Button asChild variant="ghost">
              <Link to="/tam-veri-analizi">
                BPI tam taraması <ArrowRight />
              </Link>
            </Button>
          </>
        }
      />
      {info.isPending && <Skeleton className="h-64" />}
      {info.isError && (
        <Notice
          tone="critical"
          title="Veri kataloğu yüklenemedi"
          action={<Button onClick={() => info.refetch()}>Yeniden yükle</Button>}
        >
          {errorMessage(info.error)}
        </Notice>
      )}
      {info.data && (
        <div className="space-y-6">
          {(() => {
            const saved = job.data?.persistence ?? info.data.persistence
            if (!saved || saved.state === 'not_saved') return null
            const warning = ['failed', 'unavailable'].includes(saved.state)
            const title = saved.state === 'restored' ? 'Saklanan analiz yeniden açıldı'
              : saved.state === 'saved' ? 'Analiz bu bilgisayarda saklandı'
              : saved.state === 'archived' ? 'Arşivdeki analiz açıldı' : 'Analizin saklanma durumu'
            return <Notice tone={warning ? 'warning' : 'info'} title={title}>{saved.reason}</Notice>
          })()}
          <Card className="space-y-3 p-4 sm:p-5" role="region" aria-label="Kayıtlı analizler">
            <div>
              <h2 className="text-base font-bold text-ink">Kayıtlı analizler</h2>
              <p className="mt-1 text-xs text-muted">Son kaydetme zamanı. Bir arşivi açınca kaynakları ve kayıtlı kanıtları doğrulanır.</p>
            </div>
            {history.isPending && <Skeleton className="h-12" />}
            {history.isError && (
              <Notice tone="warning" title="Analiz geçmişi alınamadı"
                action={<Button size="sm" onClick={() => history.refetch()}>Yeniden dene</Button>}>
                {errorMessage(history.error)}
              </Notice>
            )}
            {history.data?.total === 0 && <p className="text-sm text-muted">Henüz kayıtlı analiz yok.</p>}
            {!!history.data?.runs.length && (
              <ul className="divide-y divide-line border-y border-line">
                {history.data.runs.map((item) => (
                  <li key={item.run_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                      <time dateTime={item.saved_at} className="text-sm font-semibold text-ink">{fmt.dateTime(item.saved_at)}</time>
                      <code title={item.run_id} className="font-mono text-xs text-muted">{item.run_id.slice(0, 8)}</code>
                    </div>
                    {item.run_id === liveRunId ? (
                      <Badge>Güncel analiz</Badge>
                    ) : (
                      <Button size="sm" aria-label={`${item.run_id === archiveId ? 'Açık arşivi yenile' : 'Arşivi aç'} ${item.run_id.slice(0, 8)}`}
                        loading={openHistory.isPending && openHistory.variables === item.run_id}
                        disabled={running || explanation.isPending || restorePrevious.isPending || openHistory.isPending}
                        onClick={() => openHistory.mutate(item.run_id)}>
                        {item.run_id === archiveId ? 'Açık arşivi yenile' : 'Arşivi aç'}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {(historyOffset > 0 || (history.data?.total ?? 0) > historyPageSize) && (
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={historyOffset === 0}
                  onClick={() => setHistoryOffset(historyOffset - historyPageSize)}>Daha yeni</Button>
                <Button size="sm" disabled={historyOffset + historyPageSize >= (history.data?.total ?? 0)}
                  onClick={() => setHistoryOffset(historyOffset + historyPageSize)}>Daha eski</Button>
              </div>
            )}
            {openHistory.isError && (
              <Notice tone="warning" title="Arşiv açılamadı">{errorMessage(openHistory.error)}</Notice>
            )}
          </Card>
          <div className="grid gap-3 sm:grid-cols-3">
            <Card className="p-5">
              <p className="eyebrow">Analiz kaynakları</p>
              <p className="tnum mt-2 text-3xl font-bold text-ink">
                {entries.length} <span className="text-sm font-normal text-muted">veri paketi</span>
              </p>
            </Card>
            <Card className="p-5">
              <p className="eyebrow">Tekrarları ayıran kapsam</p>
              <p className="tnum mt-2 text-3xl font-bold text-ink">
                {info.data.family_count} <span className="text-sm font-normal text-muted">kaynak ailesi</span>
              </p>
            </Card>
            <Card className="p-5">
              <p className="eyebrow">Bu çalıştırmada</p>
              <p className="tnum mt-2 text-3xl font-bold text-brass">
                {selected.length} <span className="text-sm font-normal text-muted">paket seçili</span>
              </p>
            </Card>
          </div>
          <Notice tone="info" title="Kaynak sayısı, doğruluk oranı değildir">
            Aynı yayının tabloları ve geliştirici varyasyonları aynı ailede sayılır. Ülkesi/kurumu
            doğrulanmayan veriye Türk mevzuatı uygulanmaz. Kural ve ML adayları doğrulanmış ihlal değildir.
          </Notice>
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4 sm:p-5">
              <div>
                <h2 className="text-base font-bold text-ink">Kaynak × inceleme adımı</h2>
                <p className="mt-1 text-xs text-muted">
                  Her satırın kapsamını okuyun. BPI'nin bütün kaynağı kendi tam tarama ekranında açılır.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={running || archived || openHistory.isPending} onClick={() => choose(defaults)}>
                  Hazır kaynakları seç
                </Button>
                <Button
                  size="sm"
                  disabled={running || archived || openHistory.isPending}
                  onClick={() => choose(entries.filter((e) => e.available && !e.route && e.labels_available).map((e) => e.id))}
                >
                  Etiketli kaynakları seç
                </Button>
                <Button
                  size="sm"
                  disabled={running || archived || openHistory.isPending}
                  onClick={() => choose(entries.filter((e) => e.available && !e.route && e.kind === 'real_public').map((e) => e.id))}
                >
                  Gerçek kaynakları seç
                </Button>
                <Button size="sm" disabled={running || archived || openHistory.isPending} onClick={() => choose([])}>
                  Seçimi temizle
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  icon={<Play />}
                  loading={start.isPending}
                  disabled={running || archived || openHistory.isPending || restorePrevious.isPending || explanation.isPending || !selected.length}
                  onClick={() => {
                    explanation.reset()
                    start.mutate(selected)
                  }}
                >
                  Seçili kaynakları analiz et
                </Button>
              </div>
            </div>
            <div
              className="max-h-[32rem] overflow-auto"
              tabIndex={0}
              role="region"
              aria-label="Kaynak kapsam tablosu; diğer kaynaklar için kaydırın"
            >
              <table className="w-full text-left text-xs" aria-label="Veri seti kapsam matrisi">
                <thead className="sticky top-0 z-10 bg-surface-2">
                  <tr>
                    <th className="min-w-80 px-5 py-3">Veri seti ve köken</th>
                    <th className="px-3 py-3">Girdi / kaynak satırı</th>
                    {steps.map(([key, label]) => (
                      <th key={key} className="px-3 py-3">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {entries.map((source) => {
                    const result = completed
                      ? job.data?.datasets.find((d) => d.dataset_id === source.id)
                      : undefined
                    return (
                      <tr key={source.id} className="border-t border-line align-top">
                        <td className="px-5 py-4">
                          <label className="flex items-start gap-3">
                            <input
                              type="checkbox"
                              className="mt-1 accent-brass"
                              checked={selected.includes(source.id)}
                              disabled={running || archived || openHistory.isPending || !source.available || !source.input_file}
                              aria-label={`${source.name} seç`}
                              onChange={(e) =>
                                choose(
                                  e.target.checked
                                    ? [...selected, source.id]
                                    : selected.filter((id) => id !== source.id),
                                )
                              }
                            />
                            <span className="min-w-0">
                              <span className="block text-sm font-semibold text-ink">{source.name}</span>
                              <span className="mt-1 block text-[0.6875rem] text-muted">
                                {kind[source.kind] ?? source.kind} · {source.family_id}
                              </span>
                              <details className="mt-2 text-muted">
                                <summary className="cursor-pointer text-[0.6875rem]">
                                  Kaynak, kapsam ve lisans
                                </summary>
                                <p className="mt-2 max-w-lg leading-relaxed">{source.selection}</p>
                                <p className="mt-2">{source.license}</p>
                                {source.source_url.startsWith('https://') && (
                                  <a
                                    className="mt-2 inline-flex items-center gap-1 text-brass underline"
                                    href={source.source_url}
                                    target="_blank"
                                    rel="noreferrer noopener"
                                  >
                                    Yayıncıyı aç <ExternalLink className="size-3" />
                                  </a>
                                )}
                                {source.available && source.input_file && (
                                  <Button
                                    className="ml-2"
                                    size="sm"
                                    variant="ghost"
                                    onClick={() => downloadUrl(libraryApi.inputUrl(source.id))}
                                  >
                                    Girdi dosyası <Download />
                                  </Button>
                                )}
                              </details>
                              {!source.available && (
                                <span className="mt-2 block font-semibold text-warning">
                                  Bu kurulumda kaynak dosyası yok
                                </span>
                              )}
                              {source.route && (
                                <Link
                                  to={source.route}
                                  className="mt-2 inline-flex items-center gap-1 font-semibold text-brass"
                                >
                                  Tam kaynağı aç <ArrowRight className="size-3" />
                                </Link>
                              )}
                            </span>
                          </label>
                        </td>
                        <td className="tnum whitespace-nowrap px-3 py-4 text-muted">
                          {fmt.num(source.cases)} / {fmt.num(source.source_records)}
                        </td>
                        {steps.map(([key]) => (
                          <td key={key} className="px-3 py-4">
                            {source.route ? (
                              <span className="text-[0.625rem] text-muted">Ayrı ekranda</span>
                            ) : (
                              <Step value={result?.coverage[key]} />
                            )}
                          </td>
                        ))}
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Card>
          {!archived && start.isError && (
            <Notice tone="critical" title="Analiz başlatılamadı">
              {errorMessage(start.error)}
            </Notice>
          )}
          {job.isError && (
            <Notice
              tone="critical"
              title="Çalışma durumu alınamadı"
              action={
                archiveId ? (
                  <Button size="sm" loading={openHistory.isPending} onClick={() => openHistory.mutate(archiveId)}>
                    Arşivi yeniden aç
                  </Button>
                ) : (
                  <Button size="sm" onClick={() => job.refetch()}>
                    Yeniden dene
                  </Button>
                )
              }
            >
              {errorMessage(job.error)}
            </Notice>
          )}
          {running && (
            <Card className="p-5" role="region" aria-label="Çoklu analiz ilerlemesi">
              <div className="flex flex-wrap justify-between gap-3">
                <div>
                  <p role="status" className="text-sm font-bold text-ink">
                    {start.isPending
                      ? 'Çoklu analiz başlatılıyor…'
                      : job.data?.stage === 'learning'
                        ? 'Model ayrı referans gruplarında öğreniyor…'
                        : job.data?.stage === 'cancelling'
                          ? 'Analiz durduruluyor…'
                          : 'Kaynaklar canlı analiz ediliyor…'}
                  </p>
                  {!start.isPending && (
                    <p className="tnum mt-2 text-xs text-muted">
                      {entries.find((e) => e.id === job.data?.active_dataset)?.name} ·{' '}
                      {fmt.num(job.data?.processed ?? 0)} / {fmt.num(job.data?.total ?? 0)} analiz birimi
                    </p>
                  )}
                </div>
                {runId && (
                  <Button
                    size="sm"
                    icon={<Square />}
                    disabled={job.data?.stage === 'cancelling'}
                    loading={cancel.isPending}
                    onClick={() => cancel.mutate(runId)}
                  >
                    Analizi durdur
                  </Button>
                )}
              </div>
              <progress
                className="mt-4 h-2 w-full accent-brass"
                aria-label="İşlenen analiz birimleri"
                value={start.isPending ? undefined : (job.data?.processed ?? 0)}
                max={job.data?.total || 1}
              />
              <p className="mt-2 text-xs text-muted">
                Model puanı ve eşik bu çalıştırmada hesaplanır; analiz tamamlanmadan kısmi sonuç kullanılmaz.
              </p>
            </Card>
          )}
          {job.data?.status === 'failed' && (
            <Notice tone="critical" title="Çoklu analiz tamamlanamadı">
              {job.data.error} Tamamlanmamış sonuç kullanılmadı; kaynağı kontrol edip yeniden deneyin.
            </Notice>
          )}
          {job.data?.status === 'cancelled' && (
            <Notice title="Çoklu analiz durduruldu" tone="info">
              Kısmi sonuçlar kullanılmadı. Yeniden başlayabilirsiniz.
            </Notice>
          )}
          {runId && job.data?.previous_completed_run_id && (job.data.status === 'cancelled' || job.data.status === 'failed') && (
            <Button size="sm" loading={restorePrevious.isPending} onClick={() => restorePrevious.mutate(runId)}>
              Son tamamlanan analizi aç
            </Button>
          )}
          {!archived && restorePrevious.isError && (
            <Notice tone="critical" title="Önceki analiz açılamadı">
              {errorMessage(restorePrevious.error)}
            </Notice>
          )}
          {!matching && !running && (
            <Notice title="Kaynak seçimi değişti" tone="info">
              Yeni seçimle analiz yapın. Önceki sonuç yeni seçimin sonucu olarak gösterilmiyor.
            </Notice>
          )}
          {completed && (
            <section ref={resultRef} className="scroll-mt-24 space-y-5" aria-labelledby="library-results">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="eyebrow">Tamamlanan kaynaklar · {job.data?.datasets.length}</p>
                  <h2 id="library-results" className="mt-2 text-2xl font-bold text-ink">
                    {archived ? 'Arşivdeki analiz bulguları' : 'Çoklu analiz tamamlandı'}
                  </h2>
                  <p className="mt-2 text-xs text-muted">
                    Kaynağı değiştirin; her sonuç kendi kayıtları, modeli ve kapsamıyla açılır.
                  </p>
                </div>
                <select
                  aria-label="Sonucu incelenecek veri seti"
                  className="max-w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
                  value={datasetId}
                  onChange={(e) => {
                    setDataset(e.target.value)
                    setActive('')
                    setOffset(0)
                    setSearch('')
                    explanation.reset()
                  }}
                >
                  {job.data?.datasets.map((d) => (
                    <option key={d.dataset_id} value={d.dataset_id}>
                      {entries.find((e) => e.id === d.dataset_id)?.name ?? d.dataset_id}
                    </option>
                  ))}
                </select>
              </div>
              {report.isError && (
                <Notice tone="critical" title="Kaynak sonucu yüklenemedi">
                  {errorMessage(report.error)}
                </Notice>
              )}
              {report.isFetching && <Skeleton className="h-24" />}
              {report.data && !report.isError && (
                <>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {Object.entries(status).map(([key, label]) => (
                      <button
                        key={key}
                        type="button"
                        aria-pressed={filter === key}
                        onClick={() => {
                          setFilter(key)
                          setOffset(0)
                          setActive('')
                          explanation.reset()
                        }}
                        className={cn(
                          'rounded-xl border bg-surface p-5 text-left',
                          filter === key ? 'border-brass shadow-[inset_0_3px_var(--brass)]' : 'border-line',
                        )}
                      >
                        <span className="text-xs text-muted">{label}</span>
                        <strong
                          className={cn(
                            'tnum mt-2 block text-3xl',
                            key === 'review_candidate' ? 'text-serious' : 'text-ink',
                          )}
                        >
                          {fmt.num(report.data?.counts[key] ?? 0)}
                        </strong>
                      </button>
                    ))}
                  </div>
                  {report.data.model.scored_cases != null && (
                    <Notice tone="info" title="Model değerlendirmesinin kapsamı">
                      ML skoru üretilen: {fmt.num(report.data.model.scored_cases)}
                      {report.data.model.score_unit === 'process'
                        ? ' süreç'
                        : ` / ${fmt.num(report.data.counts.cases)} kayıt`}
                      . Öğrenme ve doğrulama kayıtları, ayrı değerlendirmede puanlanmış veya normal işlem
                      olarak doğrulanmış sayılmaz. Kural ve süreç adımları kendi kapsamlarıyla ayrıca çalışır.
                    </Notice>
                  )}
                  <Card className="p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h3 className="text-sm font-bold text-ink">{entry?.name} · yöntem ve ölçüm</h3>
                        <p className="mt-2 text-xs leading-relaxed text-muted">
                          {report.data.model.method ?? 'Mevcut satın alma/kapsam motoru'} ·{' '}
                          {report.data.model.train_used
                            ? `${fmt.num(report.data.model.train_used)} öğrenme / ${fmt.num(report.data.model.calibration_used ?? 0)} kalibrasyon / ${fmt.num(report.data.model.scored_cases ?? 0)} puanlanan ${report.data.model.score_unit === 'process' ? 'süreç' : 'kayıt'}`
                            : 'Tarihsel öğrenme varsa yalnız açıkça sağlanan ayrı geçmiş kullanılır.'}
                        </p>
                        <p className="mt-2 text-xs text-muted">
                          Kural: {fmt.num(report.data.counts['origin:rule'] ?? 0)} · İş akışı:{' '}
                          {fmt.num(report.data.counts['origin:workflow_rule'] ?? 0)} · ML:{' '}
                          {fmt.num(report.data.counts['origin:machine_learning'] ?? 0)} · Süreç:{' '}
                          {fmt.num(report.data.counts['origin:process_mining'] ?? 0)} bulgu
                        </p>
                      </div>
                      <Button
                        size="sm"
                        icon={<Download />}
                        loading={download.isPending}
                        onClick={() => download.mutate()}
                      >
                        Bu analizi kanıtlarıyla indir
                      </Button>
                    </div>
                    {report.data.model.supervised_attempt && (
                      <Notice className="mt-4" tone="warning" title="Denetimli öğrenme için destek yetersiz">
                        {report.data.model.supervised_attempt.reason} Etiketsiz sonuç ayrı gösterilir.
                      </Notice>
                    )}
                    <Quality report={report.data} archived={archived} />
                    <SourceFlow value={report.data.coverage.process} />
                  </Card>
                  <Card className="overflow-hidden">
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
                      <span className="text-xs text-muted">
                        {fmt.num(report.data.total_filtered)} kayıt bu filtrede · {offset + 1}–
                        {offset + report.data.rows.length} gösteriliyor
                      </span>
                      <label className="relative">
                        <span className="sr-only">Kütüphane kaydı veya bulgu ara</span>
                        <Search className="absolute left-2.5 top-2.5 size-3.5 text-muted" />
                        <input
                          className="max-w-full rounded-md border border-line bg-surface py-2 pl-8 pr-2 text-xs text-ink"
                          maxLength={120}
                          placeholder="Kaydı veya bulguyu ara"
                          value={search}
                          onChange={(e) => {
                            setSearch(e.target.value)
                            setOffset(0)
                            setActive('')
                            explanation.reset()
                          }}
                        />
                      </label>
                    </div>
                    <div className="grid items-start lg:grid-cols-[280px_minmax(0,1fr)]">
                      <div
                        role="group"
                        aria-label="Kütüphane analiz kayıtları"
                        className="max-h-72 overflow-y-auto border-b border-line lg:max-h-[900px] lg:border-b-0"
                      >
                        {report.data.rows.map((row) => (
                          <button
                            type="button"
                            key={row.case_id}
                            aria-pressed={current?.case_id === row.case_id}
                            onClick={() => {
                              setActive(row.case_id)
                              explanation.reset()
                            }}
                            className={cn(
                              'block w-full border-b border-line p-4 text-left hover:bg-surface-2',
                              current?.case_id === row.case_id &&
                                'bg-brass-soft/50 shadow-[inset_3px_0_var(--brass)]',
                            )}
                          >
                            <code className="block break-all text-[0.6875rem] font-semibold text-ink">
                              {row.case_id}
                            </code>
                            <span className="mt-2 block text-xs text-muted">
                              {row.findings[0]?.title ?? 'Seçili kontrollerde işaret yok'}
                            </span>
                          </button>
                        ))}
                        {!report.data.rows.length && (
                          <p className="p-5 text-sm text-muted">
                            Bu filtrede kayıt yok. Durumu veya aramayı değiştirin.
                          </p>
                        )}
                      </div>
                      <div className="min-w-0 lg:border-l lg:border-line">
                        {detail.isFetching && <Skeleton className="m-5 h-48" />}
                        {detail.isError && (
                          <Notice className="m-4" tone="critical" title="Kaynak kanıtı alınamadı">
                            {errorMessage(detail.error)}
                          </Notice>
                        )}
                        {detail.data &&
                          current &&
                          detail.data.case.id === current.case_id &&
                          !detail.isError && (
                            <Evidence
                              detail={detail.data}
                              busy={explanation.isPending || openHistory.isPending}
                              archived={archived}
                              onExplain={() => {
                                if (runId && report.data) explanation.mutate({
                                  runId, datasetId, caseId: current.case_id, hash: report.data.analysis_sha256,
                                })
                              }}
                            />
                          )}
                        {!archived && explanation.isError && explanationForCurrent && (
                          <Notice className="m-4" tone="warning" title="Model çağrısı tamamlanamadı">
                            {errorMessage(explanation.error)}
                          </Notice>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center justify-between border-t border-line p-3">
                      <Button
                        size="sm"
                        disabled={!offset}
                        onClick={() => {
                          setOffset(Math.max(0, offset - 80))
                          setActive('')
                        }}
                      >
                        Önceki kayıtlar
                      </Button>
                      <Button
                        size="sm"
                        disabled={offset + 80 >= report.data.total_filtered}
                        onClick={() => {
                          setOffset(offset + 80)
                          setActive('')
                        }}
                      >
                        Sonraki kayıtlar
                      </Button>
                    </div>
                  </Card>
                  <Notice tone="info" title="Ölçüm ve kullanım sınırları">
                    {report.data.limitations.map((text) => (
                      <p key={text} className="mb-1">
                        {text}
                      </p>
                    ))}
                    <p>
                      Model puanı olasılık, kalibrasyon eşiği yasal süre değildir. Öğrenme/kalibrasyon
                      grubundaki kayıtlar model değerlendirmesi yapılmış gibi sayılmaz.
                    </p>
                  </Notice>
                </>
              )}
            </section>
          )}
        </div>
      )}
    </Page>
  )
}
