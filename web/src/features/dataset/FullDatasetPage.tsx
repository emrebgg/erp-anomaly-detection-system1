import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Database, Download, ExternalLink, Play, Search, ShieldCheck, Square } from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { fullDatasetApi, type DatasetRow, type FullDatasetRun } from '@/lib/api/dataset'
import { errorMessage } from '@/lib/api/client'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { CaseEvidence } from './DatasetPage'

type Status = DatasetRow['status']
const statuses = {
  review_candidate: { label: 'İnceleme adayı', tone: 'serious' as const, count: 'candidates' as const },
  no_signal: { label: 'İşaret yok', tone: 'neutral' as const, count: 'no_signal' as const },
  excluded: { label: 'Kapsam dışı', tone: 'warning' as const, count: 'excluded' as const },
}

function BpiModel({ result, row }: { result: FullDatasetRun; row: DatasetRow }) {
  const client = useQueryClient()
  const key = ['bpi-model', result.run_id]
  const saved = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => fullDatasetApi.explanations(result.run_id, signal),
    retry: 0,
  })
  const generate = useMutation({
    mutationFn: () => fullDatasetApi.explain(result.run_id, row.case_id, result.analysis_sha256),
    onSuccess: () => client.invalidateQueries({ queryKey: key }),
  })
  const attempts = saved.data?.attempts.filter((a) => a.case_id === row.case_id && a.analysis_sha256 === result.analysis_sha256)
  const latestAttempt = attempts?.at(-1)
  const receipt = attempts?.filter((attempt) => attempt.state === 'accepted').at(-1)
  return (
    <section className="space-y-4 border-t border-line p-4 sm:p-5" aria-label="BPI yerel model açıklaması">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-base font-bold text-ink">Yerel model: gerekçe ve eksik belgeler</h3>
        <Button
          variant="primary"
          size="sm"
          loading={generate.isPending}
          disabled={row.status !== 'review_candidate'}
          onClick={() => generate.mutate()}
        >
          {latestAttempt ? 'Model açıklamasını yeniden yaz' : 'Model açıklaması yaz'}
        </Button>
      </div>
      <p className="text-xs leading-relaxed text-muted">
        Seçili adayın özgün olayları ve hesaplanan bulguları modele gönderilir. Kurum ve uygulanacak hukuk
        doğrulanamadığından mevzuat çekimserliği korunur. Taslak uzman kararı değildir; metnin doğruluğu
        otomatik onaylanmaz.
      </p>
      {saved.data?.persistence && (
        <p role="status" className="text-xs text-muted">
          {saved.data.persistence.reason}
        </p>
      )}
      {(generate.isError || saved.isError) && (
        <Notice tone="critical" title="Model yanıtı alınamadı">
          {errorMessage(generate.error ?? saved.error)}
        </Notice>
      )}
      {receipt && saved.data && (receipt.explanation_engine_sha256 !== saved.data.current_explanation_engine_sha256 || receipt.source_adapter_sha256 !== saved.data.current_source_adapter_sha256) && (
        <Notice tone="warning" title="Önceki yazım sürümünden kalan taslak">
          Ham yanıt geçmiş kanıt olarak korunur. Güncel olay ve yazım denetimleri için model açıklamasını yeniden yazın.
        </Notice>
      )}
      {!latestAttempt && !generate.isPending && (
        <p className="text-xs text-muted">
          Bu kalem için henüz model yanıtı yok. Tarama bulguları yukarıda ayrıca gösterilir.
        </p>
      )}
      {latestAttempt?.state === 'failed' && (
        <Notice tone="warning" title="Son model denemesi kabul edilmedi">
          {latestAttempt.failure_code ?? 'Yanıt dayanak veya biçim kontrolünü geçmedi.'} Ham deneme kanıt dosyasında
          saklandı. {receipt && 'Önceki kabul edilen taslak aşağıda.'}
        </Notice>
      )}
      {receipt && (
        <div className="space-y-4" data-testid="bpi-written-draft">
          {receipt.draft?.map((draft, i) => (
            <article
              key={i}
              className="space-y-3 rounded-lg border border-line bg-surface-2/40 p-4 text-sm leading-relaxed text-ink-2"
            >
              <h4 className="font-semibold text-ink">{draft.title}</h4>
              <p className="whitespace-pre-wrap">{draft.text}</p>
              <div>
                <p className="text-xs font-semibold text-ink">Mevzuat kapsamı</p>
                <p className="mt-1 whitespace-pre-wrap">{draft.legal_context}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-ink">Eksik bilgi ve inceleme</p>
                <p className="mt-1 whitespace-pre-wrap">{draft.missing_information}</p>
              </div>
              <p className="break-all font-mono text-xs text-muted">
                Dayanak olaylar: {draft.evidence_ids.join(', ')}
              </p>
            </article>
          ))}
          <p className="text-xs text-muted">
            Gerçek model yanıtı · yalnız dayanak bağları ve yanıt biçimi doğrulandı · hukuki/içerik doğruluğu
            ölçülmedi.
          </p>
        </div>
      )}
      {!!saved.data?.attempts.length && (
        <Button
          size="sm"
          icon={<Download />}
          onClick={() =>
            saveJson(
              {
                run_id: result.run_id,
                analysis_sha256: result.analysis_sha256,
                explanations: saved.data?.attempts,
              },
              `bpi-model-${result.run_id}.json`,
            )
          }
        >
          Model yanıtlarını indir
        </Button>
      )}
      {receipt && (
        <details className="text-xs text-muted">
          <summary className="cursor-pointer">Yanıt doğrulama kimliği</summary>
          <p className="mt-2 break-all font-mono">{receipt.explanation_sha256}</p>
        </details>
      )}
    </section>
  )
}

function FullResults({ result }: { result: FullDatasetRun }) {
  const [filter, setFilter] = useState<Status>('review_candidate')
  const [control, setControl] = useState('all')
  const [search, setSearch] = useState('')
  const [active, setActive] = useState('')
  const sourceMap = useMemo(() => new Map(result.cases.map((c) => [c.case_id, c])), [result])
  const rows = useMemo(
    () =>
      result.rows.filter(
        (r) =>
          r.status === filter &&
          (control === 'all' || r.findings.some((f) => f.control === control)) &&
          `${r.case_id} ${r.findings.map((f) => f.title).join(' ')}`
            .toLocaleLowerCase('tr-TR')
            .includes(search.toLocaleLowerCase('tr-TR')),
      ),
    [result, filter, control, search],
  )
  const selected = rows.find((r) => r.case_id === active) ?? rows[0]
  const source = selected && sourceMap.get(selected.case_id)
  return (
    <div className="space-y-5">
      <div role="group" className="grid gap-3 sm:grid-cols-3" aria-label="Tam kaynak sonuçları">
        {(Object.entries(statuses) as [Status, (typeof statuses)[Status]][]).map(([key, item]) => (
          <button
            key={key}
            type="button"
            aria-pressed={filter === key}
            onClick={() => {
              setFilter(key)
              setControl('all')
              setActive('')
            }}
            className={cn(
              'rounded-xl border bg-surface p-5 text-left transition-colors hover:border-brass',
              filter === key ? 'border-brass shadow-[inset_0_3px_var(--brass)]' : 'border-line',
            )}
          >
            <span className="block text-xs font-semibold text-muted">{item.label}</span>
            <span
              className={cn(
                'tnum mt-2 block text-3xl font-bold',
                key === 'review_candidate' ? 'text-serious' : 'text-ink',
              )}
            >
              {fmt.num(result.counts[item.count])}
            </span>
            <span className="mt-2 block text-xs text-muted">
              {key === 'review_candidate'
                ? 'Bütün adayların olaylarını açın'
                : key === 'no_signal'
                  ? 'Normal olduğu doğrulanmadı · 12 örnek'
                  : 'Otomatik karar verilmedi · 12 örnek'}
            </span>
          </button>
        ))}
      </div>
      <Card className="overflow-hidden">
        <div className="border-b border-line p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-ink">Hangi kontrol, hangi bulgu?</h3>
              <p className="mt-1 text-xs leading-relaxed text-muted">
                Kontrole dokunun; bulgular ve dayanak olayları hemen altında. Bir kalem birden çok kontrolle
                işaretlenebilir.
              </p>
            </div>
            {control !== 'all' && (
              <Button size="sm" onClick={() => setControl('all')}>
                Bütün kontroller
              </Button>
            )}
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {result.controls.map((c) => (
              <button
                key={c.id}
                type="button"
                aria-pressed={control === c.id}
                onClick={() => {
                  setControl(c.id)
                  setFilter('review_candidate')
                  setActive('')
                }}
                className={cn(
                  'flex items-start justify-between gap-3 rounded-lg border p-3 text-left text-xs transition-colors hover:border-brass',
                  control === c.id ? 'border-brass bg-brass-soft/40' : 'border-line',
                )}
              >
                <span className="min-w-0">
                  <span className="block font-semibold text-ink">{c.title}</span>
                  <span className="mt-1 block text-muted">
                    {fmt.num(c.evaluated ?? 0)} kaleme uygulanabildi
                  </span>
                </span>
                <span className="tnum shrink-0 text-lg font-bold text-serious">
                  {c.flagged ?? 0}
                  <span className="block text-[0.625rem] font-normal text-muted">işaret</span>
                </span>
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
          <p className="text-xs text-muted" role="status">
            {filter === 'review_candidate'
              ? `${rows.length} / ${result.counts.candidates} aday gösteriliyor; bütün adaylar raporda.`
              : `${rows.length} örnek gösteriliyor; toplam ${fmt.num(result.counts[statuses[filter].count])} kalemin tamamı tarandı.`}
          </p>
          <label className="relative">
            <span className="sr-only">Tam veri bulgularında ara</span>
            <Search className="absolute left-2.5 top-2.5 size-3.5 text-muted" />
            <input
              className="max-w-full rounded-md border border-line bg-surface py-2 pl-8 pr-2 text-xs text-ink"
              placeholder="Kalem veya bulgu ara"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setActive('')
              }}
            />
          </label>
        </div>
        <div className="grid items-start lg:grid-cols-[280px_minmax(0,1fr)]">
          <div
            role="group"
            className="max-h-72 overflow-y-auto border-b border-line lg:max-h-[850px] lg:border-b-0"
            aria-label="Tam veri kalemleri"
          >
            {rows.map((row) => (
              <button
                type="button"
                key={row.case_id}
                aria-pressed={selected?.case_id === row.case_id}
                onClick={() => setActive(row.case_id)}
                className={cn(
                  'block w-full border-b border-line px-4 py-4 text-left transition-colors hover:bg-surface-2',
                  selected?.case_id === row.case_id && 'bg-brass-soft/60 shadow-[inset_3px_0_var(--brass)]',
                )}
              >
                <span className="block font-mono text-xs font-semibold text-ink">{row.case_id}</span>
                <Badge className="mt-2" tone={statuses[row.status].tone}>
                  {statuses[row.status].label}
                </Badge>
                <span className="mt-2 block text-xs leading-relaxed text-muted">
                  {row.findings[0]?.title ??
                    row.exclusions[0] ??
                    `${row.evaluated_controls.length} kontrol uygulandı`}
                </span>
              </button>
            ))}
            {!rows.length && (
              <p className="p-5 text-sm text-muted">
                Bu filtrede kalem yok. Aramayı temizleyin veya başka kontrol seçin.
              </p>
            )}
          </div>
          <div className="min-w-0 lg:border-l lg:border-line">
            {source && selected && <CaseEvidence key={source.case_id} source={source} row={selected} />}
            {source && selected && (
              <BpiModel key={`${result.run_id}:${selected.case_id}`} result={result} row={selected} />
            )}
          </div>
        </div>
      </Card>
      <Notice title="Sonucu doğru yorumlayın" tone="info">
        <ul className="space-y-1">
          {result.limitations.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
        <p className="mt-3">
          Rapor bütün adayları ve her adayın bütün kaynak olaylarını içerir. İşaretsiz ve kapsam dışı
          kalemlerden yalnız ilk 12 örnek rapora alınır; yukarıdaki toplamlar bütün kaynaktan hesaplanır.
        </p>
      </Notice>
      <details className="rounded-lg border border-line bg-surface p-4 text-xs text-muted">
        <summary className="cursor-pointer font-semibold text-ink">Kaynak ve hesap doğrulaması</summary>
        <dl className="mt-4 space-y-3 break-all font-mono text-[0.6875rem]">
          <div>
            <dt>Özgün XES SHA-256</dt>
            <dd className="mt-1 text-ink-2">{result.input_sha256}</dd>
          </div>
          <div>
            <dt>Kontrol motoru SHA-256</dt>
            <dd className="mt-1 text-ink-2">{result.engine_sha256}</dd>
          </div>
          <div>
            <dt>Analiz SHA-256</dt>
            <dd className="mt-1 text-ink-2">{result.analysis_sha256}</dd>
          </div>
          <div>
            <dt>Çalıştırma kimliği</dt>
            <dd className="mt-1 text-ink-2">{result.run_id}</dd>
          </div>
        </dl>
      </details>
    </div>
  )
}

export default function FullDatasetPage() {
  const client = useQueryClient()
  const info = useQuery({
    queryKey: ['dataset-full-info'],
    queryFn: ({ signal }) => fullDatasetApi.info(signal),
    retry: 0,
    refetchOnWindowFocus: false,
  })
  const start = useMutation({
    mutationFn: fullDatasetApi.start,
    onSuccess: (job) => {
      client.setQueryData(['dataset-full-job', job.job_id], job)
      void client.invalidateQueries({ queryKey: ['dataset-full-info'] })
    },
  })
  const jobId = start.isPending ? null : (start.data?.job_id ?? info.data?.current_job_id)
  const job = useQuery({
    queryKey: ['dataset-full-job', jobId],
    queryFn: ({ signal }) => fullDatasetApi.job(jobId!, signal),
    enabled: !!jobId,
    refetchInterval: (q) => (q.state.data?.status === 'running' ? 750 : false),
    refetchOnWindowFocus: false,
    retry: 1,
  })
  const cancel = useMutation({
    mutationFn: fullDatasetApi.cancel,
    onSuccess: (data) => client.setQueryData(['dataset-full-job', data.job_id], data),
  })
  const result =
    !start.isPending && !start.isError && !job.isError && job.data?.status === 'completed'
      ? job.data.result
      : undefined
  const running = start.isPending || (!job.isError && job.data?.status === 'running')
  const resultsRef = useRef<HTMLElement>(null)
  useEffect(() => {
    if (result) resultsRef.current?.scrollIntoView({ behavior: 'instant', block: 'start' })
  }, [result]) // Focus each completed run once; filtering keeps the reader's position.
  const progress = job.data ? Math.min(job.data.processed_cases, job.data.total_cases) : 0
  return (
    <Page>
      <PageHeader
        eyebrow={
          <>
            <Database className="size-4 text-brass" /> BPI Challenge 2019 · Bütün kaynak
          </>
        }
        title="Tam veri seti. İzlenebilir bulgular."
        lead="Özgün olay dosyasını baştan tarayın. Her inceleme adayını, sayısal gerekçesi ve kaynak olaylarıyla açın."
        actions={
          <Button asChild variant="ghost">
            <Link to="/veri-analizi">
              87 kalemlik hızlı gösterim <ArrowRight />
            </Link>
          </Button>
        }
      />
      {info.isPending && <Skeleton className="h-64" />}
      {info.isError && (
        <Notice
          tone="critical"
          title="Kaynak bilgisi alınamadı"
          action={
            <Button size="sm" onClick={() => info.refetch()}>
              Yeniden yükle
            </Button>
          }
        >
          {errorMessage(info.error)}
        </Notice>
      )}
      {info.data && (
        <div className="space-y-6">
          <Card className="overflow-hidden">
            <div className="grid gap-6 p-5 sm:p-6 lg:grid-cols-[1.2fr_1fr]">
              <div>
                <div className="flex flex-wrap gap-2">
                  <Badge tone="good" dot>
                    Gerçek, anonim kaynak
                  </Badge>
                  <Badge>{info.data.provenance.license}</Badge>
                  <Badge>Örneklem kullanılmaz</Badge>
                </div>
                <h2 className="mt-4 text-xl font-bold text-ink">BPI Challenge 2019</h2>
                <p className="mt-2 text-sm leading-relaxed text-muted">
                  Gerçek bir işletmenin satın alma kayıtları. Kaynak dosyadaki bütün kalemler ve olaylar bu
                  bilgisayarda okunur; hazır alarm dosyası kullanılmaz.
                </p>
                <dl className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3">
                  {[
                    ['Satın alma kalemi', info.data.counts.cases],
                    ['Kaynak olay', info.data.counts.events],
                    ['Satın alma belgesi', info.data.counts.purchase_documents],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt className="text-xs text-muted">{label}</dt>
                      <dd className="tnum mt-1 text-xl font-bold text-ink">{fmt.num(Number(value))}</dd>
                    </div>
                  ))}
                </dl>
                <Button asChild className="mt-4" size="sm" variant="ghost">
                  <a href={info.data.provenance.source_url} target="_blank" rel="noreferrer noopener">
                    Özgün kaynağı aç <ExternalLink />
                  </a>
                </Button>
              </div>
              <div className="flex flex-col justify-between gap-4 rounded-lg border border-line bg-surface-2/50 p-4">
                <div>
                  <p className="eyebrow">Kaynak → Kontrol → Bulgu → Kanıt</p>
                  <h3 className="mt-3 text-base font-bold text-ink">Altı süreç kontrolü, bütün kalemler</h3>
                  <p className="mt-2 text-xs leading-relaxed text-muted">
                    Olay sırası ve kayıt yokluğu değerlendirilir. Dosya kimliği ve kayıt sayıları
                    doğrulanmadan sonuç yayımlanmaz. Tarama sırasında başka ekranları kullanabilirsiniz.
                  </p>
                </div>
                <p className="text-xs leading-relaxed text-muted">{info.data.message}</p>
                <Button
                  size="lg"
                  variant="primary"
                  icon={<Play />}
                  loading={start.isPending}
                  disabled={!info.data.available || running}
                  onClick={() => {
                    cancel.reset()
                    start.mutate()
                  }}
                >
                  {running
                    ? 'Tam kaynak taranıyor…'
                    : result
                      ? 'Tam taramayı yeniden çalıştır'
                      : 'Tam veri setini tara'}
                </Button>
                <p className="flex items-center gap-2 text-xs text-muted">
                  <ShieldCheck className="size-4 shrink-0 text-brass" /> Çevrimdışı çalışır · Kaynak ve
                  kullanıcı kayıtlarını değiştirmez
                </p>
              </div>
            </div>
            <div className="border-t border-line bg-surface-2/50 px-5 py-3 text-xs leading-relaxed text-muted">
              Yöntem: deterministik süreç kontrolleri; taramada öğrenilmiş model kullanılmaz. Seçili aday için
              yerel model ayrıca açıklama yazar. İşaretler belge incelemesi adayıdır; doğrulanmış hile veya
              mevzuat ihlali değildir.
            </div>
          </Card>
          {start.isError && (
            <Notice tone="critical" title="Tarama başlatılamadı">
              {errorMessage(start.error)} Önceki sonuç gösterilmiyor; yeniden deneyin.
            </Notice>
          )}
          {job.isError && (
            <Notice
              tone="critical"
              title="Tarama durumuna ulaşılamadı"
              action={
                <Button size="sm" onClick={() => job.refetch()}>
                  Durumu yeniden al
                </Button>
              }
            >
              {errorMessage(job.error)} Tamamlandığı doğrulanmadan sonuç gösterilmez.
            </Notice>
          )}
          {running && !job.isError && (
            <Card role="region" className="p-5" aria-label="Tam tarama ilerlemesi">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div role="status">
                    <h2 className="text-base font-bold text-ink">
                      {start.isPending
                        ? 'Tarama başlatılıyor…'
                        : job.data?.stage === 'verifying'
                          ? 'Kaynak kimliği doğrulanıyor…'
                          : 'Özgün olaylar okunuyor…'}
                    </h2>
                  </div>
                  {!start.isPending && (
                    <p className="tnum mt-2 text-sm text-muted">
                      {fmt.num(progress)} / {fmt.num(info.data.counts.cases)} kalem ·{' '}
                      {fmt.num(job.data?.processed_events ?? 0)} olay işlendi
                    </p>
                  )}
                </div>
                {jobId && (
                  <Button
                    size="sm"
                    icon={<Square />}
                    loading={cancel.isPending}
                    disabled={cancel.isPending || job.data?.cancel_requested}
                    onClick={() => cancel.mutate(jobId)}
                  >
                    {job.data?.cancel_requested ? 'Durduruluyor…' : 'Taramayı durdur'}
                  </Button>
                )}
              </div>
              <progress
                className="mt-4 h-2 w-full accent-brass"
                aria-label="Taranan kalemler"
                value={start.isPending ? undefined : progress}
                max={info.data.counts.cases}
              />
              <p className="mt-2 text-xs text-muted">
                Bütünlük denetimi bitene kadar kısmi sonuç gösterilmez. Sayfa değiştirseniz de tarama sürer.
              </p>
            </Card>
          )}
          {cancel.isError && job.data?.status === 'running' && (
            <Notice tone="critical" title="Durdurma isteği iletilemedi">
              {errorMessage(cancel.error)} Durumu yeniden alıp deneyin.
            </Notice>
          )}
          {!start.isPending && !start.isError && job.data?.status === 'failed' && (
            <Notice tone="critical" title="Tarama doğrulanamadı">
              {job.data.error} Kısmi sonuç kullanılmadı.
            </Notice>
          )}
          {!start.isPending && job.data?.status === 'cancelled' && (
            <Notice title="Tarama durduruldu" tone="info">
              Kısmi sonuç kullanılmadı. Yeniden başlatabilirsiniz.
            </Notice>
          )}
          {!running && !result && !jobId && (
            <Card className="p-6">
              <h2 className="text-base font-bold text-ink">Sonuç görmek için tam taramayı başlatın</h2>
              <p className="mt-2 text-sm text-muted">
                Sonuçlar bu çalıştırmanın kaynak olaylarından hesaplanacak. Hızlı gösterimin 87 kalemlik
                sonuçları buraya taşınmaz.
              </p>
            </Card>
          )}
          {result && (
            <section ref={resultsRef} className="scroll-mt-24 space-y-5" aria-labelledby="full-results">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="eyebrow">Kaynak doğrulandı · Bütün kalemler hesaplandı</p>
                  <h2 id="full-results" className="mt-2 text-2xl font-bold text-ink">
                    Tam tarama tamamlandı
                  </h2>
                  <p className="tnum mt-2 text-xs text-muted">
                    {fmt.num(result.counts.cases)} kalem / {fmt.num(result.counts.events)} olay ·{' '}
                    {fmt.num(result.duration_seconds)} saniye · {fmt.dateTime(result.executed_at)}
                  </p>
                </div>
                <Button
                  icon={<Download />}
                  size="sm"
                  onClick={() => saveJson(result, 'bpi2019-tam-tarama-ve-kanitlar.json')}
                >
                  Tam taramayı kanıtlarıyla indir
                </Button>
              </div>
              <FullResults key={result.run_id} result={result} />
            </section>
          )}
        </div>
      )}
    </Page>
  )
}
