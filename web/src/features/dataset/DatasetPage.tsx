import { useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  ArrowDown,
  ArrowRight,
  Check,
  Database,
  Download,
  ExternalLink,
  FileSearch,
  Play,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, EmptyState, Notice, Skeleton, Stat } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { datasetApi, type DatasetCase, type DatasetRow } from '@/lib/api/dataset'
import { errorMessage } from '@/lib/api/client'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'

const status = {
  review_candidate: { label: 'İnceleme adayı', tone: 'serious' as const },
  no_signal: { label: 'İşaret yok', tone: 'neutral' as const },
  excluded: { label: 'Kapsam dışı', tone: 'warning' as const },
}
const activities: Record<string, string> = {
  'Create Purchase Order Item': 'Sipariş oluşturma',
  'Record Goods Receipt': 'Mal kabul',
  'Record Invoice Receipt': 'Fatura girişi',
  'Clear Invoice': 'Fatura kapatma',
}
const utc = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'UTC' })

export function CaseEvidence({ source, row }: { source: DatasetCase; row?: DatasetRow }) {
  const [page, setPage] = useState(0)
  const events = useMemo(
    () =>
      [...source.events].sort(
        (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp) || a.source_order - b.source_order,
      ),
    [source],
  )
  const evidence = new Set(row?.findings.flatMap((f) => f.focus_event_ids) ?? [])
  const eventMap = useMemo(() => new Map(events.map((event) => [event.event_id, event])), [events])
  return (
    <article className="min-w-0 space-y-6 p-4 sm:p-6" aria-label="Seçili kalemin kanıtları">
      <header>
        <p className="eyebrow">Kaynak kalem · {source.case_id}</p>
        <h3 className="mt-2 text-lg font-bold text-ink">
          {row?.findings[0]?.title ?? (row ? status[row.status].label : 'Kaynak olayları')}
        </h3>
        {row && row.findings.length > 1 && (
          <Badge tone="serious" className="mt-2">
            Bu kalemde {row.findings.length} ayrı bulgu
          </Badge>
        )}
        <p className="mt-2 break-words text-xs text-muted">
          Belge {source.purchase_document} · {source.item_category}
        </p>
      </header>
      {row?.findings.map((f) => (
        <section key={f.id} className="space-y-4" aria-label="Bulgunun gerekçesi">
          {row && row.findings.length > 1 && <h4 className="text-sm font-bold text-ink">{f.title}</h4>}
          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-lg border border-line bg-surface-2/60 p-4">
              <p className="eyebrow">Beklenen süreç</p>
              <p className="mt-2 text-sm leading-relaxed text-ink-2">{f.expected}</p>
            </div>
            <div className="rounded-lg border border-serious/25 bg-serious-soft p-4">
              <p className="eyebrow text-serious">Veride gözlenen</p>
              <p className="mt-2 break-words text-sm leading-relaxed text-ink-2">{f.observation}</p>
            </div>
          </div>
          <dl className="grid gap-3 sm:grid-cols-3">
            {f.facts.map((x) => (
              <div key={x.label} className="rounded-md border border-line px-3 py-3">
                <dt className="text-xs text-muted">{x.label}</dt>
                <dd className="mt-1 break-words font-mono text-sm font-semibold text-ink">
                  {typeof x.value === 'number' ? fmt.num(x.value) : utc.format(new Date(x.value))}
                </dd>
              </div>
            ))}
          </dl>
          <div
            className="rounded-lg border border-brass/30 bg-brass-soft/30 p-4"
            aria-label="Doğrudan dayanak olayları"
          >
            <h4 className="text-sm font-bold text-ink">Bulgunun dayandığı olaylar</h4>
            <ul className="mt-3 space-y-2">
              {f.focus_event_ids.slice(0, 3).map((id) => {
                const event = eventMap.get(id)
                return event ? (
                  <li key={id} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span>
                      <strong className="block text-ink-2">
                        {activities[event.activity] ?? event.activity}
                      </strong>
                      <code className="break-all text-muted">{id}</code>
                    </span>
                    <time dateTime={event.timestamp} className="tnum text-ink-2">
                      {utc.format(new Date(event.timestamp))} UTC
                    </time>
                  </li>
                ) : null
              })}
            </ul>
            {f.focus_event_ids.length > 3 && (
              <p className="mt-2 text-xs text-muted">
                {f.focus_event_ids.length - 3} ek dayanak olayı tam geçmişte.
              </p>
            )}
            {f.evidence_ids.length > f.focus_event_ids.length && (
              <p className="mt-3 text-xs leading-relaxed text-muted">
                Kayıt yokluğu, kalemin bütün {events.length} olayı taranarak hesaplandı. Vurgu kapatma
                olaylarını gösterir.
              </p>
            )}
          </div>
          <div className="border-l-2 border-brass pl-4">
            <h4 className="text-sm font-bold text-ink">Neden inceleme adayı?</h4>
            <p className="mt-2 break-words text-sm leading-relaxed text-ink-2">{f.explanation}</p>
            <p className="mt-2 text-xs leading-relaxed text-muted">{f.alternative}</p>
            <p className="mt-2 text-[0.6875rem] text-brass">
              Olaylardan hesaplanan gerekçe · LLM kullanılmadı · Hukuki karar değildir
            </p>
          </div>
        </section>
      ))}
      {row?.status === 'excluded' && (
        <Notice tone="warning" title="Bu kalem için otomatik karar verilmedi">
          {row.exclusions.join(' ')}
        </Notice>
      )}
      {row?.status === 'no_signal' && (
        <Notice tone="neutral" title="Uygulanabilen kontrollerde işaret yok">
          Bu sonuç kalemin hatasız olduğunu kanıtlamaz. {row.evaluated_controls.length} kontrol uygulanabildi;
          diğer kontroller akış veya olay kapsamı nedeniyle uygulanmadı.
        </Notice>
      )}
      <section aria-label="Olay zaman çizelgesi">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h4 className="flex items-center gap-2 text-sm font-bold text-ink">
            <Database className="size-4 text-brass" /> Kaynak olayları · {events.length}
          </h4>
          <span className="text-xs text-muted">Zaman sırası · UTC · Vurgulu olaylar doğrudan dayanak</span>
        </div>
        <ol className="space-y-2">
          {events.slice(page * 25, (page + 1) * 25).map((e) => (
            <li
              key={e.event_id}
              className={cn(
                'relative rounded-md border px-4 py-3',
                evidence.has(e.event_id)
                  ? 'border-serious/30 bg-serious-soft/40'
                  : 'border-line bg-surface-2/30',
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-ink">{activities[e.activity] ?? e.activity}</span>
                <time className="tnum text-xs text-ink-2" dateTime={e.timestamp}>
                  {utc.format(new Date(e.timestamp))}
                </time>
              </div>
              <p className="mt-1 break-all font-mono text-[0.6875rem] text-muted">
                {e.event_id} · {e.activity} · {e.resource}
              </p>
            </li>
          ))}
        </ol>
        {events.length > 25 && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <span>
              {page * 25 + 1}–{Math.min((page + 1) * 25, events.length)} / {events.length} olay
            </span>
            <div className="flex gap-2">
              <Button size="sm" disabled={!page} onClick={() => setPage((p) => p - 1)}>
                Önceki olaylar
              </Button>
              <Button
                size="sm"
                disabled={(page + 1) * 25 >= events.length}
                onClick={() => setPage((p) => p + 1)}
              >
                Sonraki olaylar
              </Button>
            </div>
          </div>
        )}
      </section>
    </article>
  )
}

export default function DatasetPage() {
  const query = useQuery({
    queryKey: ['dataset-demo'],
    queryFn: ({ signal }) => datasetApi.catalog(signal),
    staleTime: 0,
    // The immutable source is revalidated on opening this page. Switching to a
    // report or another browser tab must not unmount a completed demonstration.
    refetchOnWindowFocus: false,
    retry: 0,
  })
  const [category, setCategory] = useState('all')
  const [filter, setFilter] = useState('review_candidate')
  const [search, setSearch] = useState('')
  const [active, setActive] = useState('')
  const resultRef = useRef<HTMLElement>(null)
  const run = useMutation({
    mutationFn: datasetApi.analyze,
    onSuccess: (data) => {
      setActive(
        data.rows.find((r) => r.status === 'review_candidate')?.case_id ?? data.rows[0]?.case_id ?? '',
      )
      setFilter(data.counts.candidates ? 'review_candidate' : 'all')
      setSearch('')
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: 'instant', block: 'start' }))
    },
  })
  const data = query.data
  // A refreshed or invalid source cannot leave an older run presented as current.
  const result =
    !query.isError &&
    !query.isFetching &&
    !run.isPending &&
    !run.isError &&
    run.data?.input_sha256 === data?.input_sha256
      ? run.data
      : undefined
  const categories = useMemo(() => [...new Set(data?.cases.map((c) => c.item_category) ?? [])], [data])
  const selected = useMemo(
    () => data?.cases.filter((c) => category === 'all' || c.item_category === category) ?? [],
    [data, category],
  )
  const sourceMap = useMemo(() => new Map(data?.cases.map((c) => [c.case_id, c]) ?? []), [data])
  const rows = useMemo(
    () =>
      (result?.rows ?? []).filter(
        (r) =>
          (filter === 'all' || r.status === filter) &&
          `${r.case_id} ${r.findings.map((f) => f.title).join(' ')}`
            .toLocaleLowerCase('tr-TR')
            .includes(search.toLocaleLowerCase('tr-TR')),
      ),
    [result, filter, search],
  )
  const activeRow = rows.find((r) => r.case_id === active) ?? rows[0]
  const source = activeRow ? sourceMap.get(activeRow.case_id) : undefined

  return (
    <Page>
      <PageHeader
        eyebrow={
          <>
            <Database className="size-4 text-brass" /> Gerçek veri üzerinde gösterim
          </>
        }
        title="Veri seti ve bulgular"
        lead="Kaynak kayıtları görün. Analizi çalıştırın. Her işaretin hangi olaydan ve hangi hesaplamadan çıktığını inceleyin."
        actions={
          <Button asChild variant="ghost">
            <Link to="/satin-alma-inceleme?upload=1">
              Kendi dosyamı incele <ArrowRight />
            </Link>
          </Button>
        }
      />
      {query.isPending && <Skeleton className="h-64" />}
      {query.isError && (
        <Notice
          tone="critical"
          title="Veri seti yüklenemedi"
          action={
            <Button size="sm" onClick={() => query.refetch()}>
              Yeniden yükle
            </Button>
          }
        >
          {errorMessage(query.error)}
        </Notice>
      )}
      {data && !query.isError && (
        <div className="space-y-6">
          <Button asChild><Link to="/veri-kutuphanesi">Diğer veri setlerini analiz et <ArrowRight /></Link></Button>
          <Link
            to="/tam-veri-analizi"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-brass/40 bg-brass-soft/50 p-5 text-sm text-ink"
          >
            <span>
              <strong className="block">Örneklemin ötesine geçin: tam veri setini tarayın</strong>
              <span className="mt-1 block text-xs text-muted">
                251.734 kalem · 1.595.923 olay · bütün adaylar ve kaynak kanıtları
              </span>
            </span>
            <span className="flex items-center gap-2 font-semibold text-brass-strong">
              Tam veri taraması <ArrowRight className="size-4" />
            </span>
          </Link>
          <Card className="overflow-hidden">
            <div className="grid lg:grid-cols-[1.2fr_1fr]">
              <div className="p-5 sm:p-6">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="eyebrow">1 · İncelenen veri seti</span>
                  <Badge tone="good" dot>
                    Gerçek, anonim kaynak
                  </Badge>
                  <Badge>{data.provenance.license}</Badge>
                </div>
                <h2 className="mt-4 text-2xl font-bold text-ink">{data.provenance.name}</h2>
                <p className="mt-2 text-sm leading-relaxed text-muted">
                  Gerçek bir işletmenin satın alma süreç olayları. Bu uygulamadaki örneklem, özgün kaynaktan
                  alınan tam kalem geçmişlerini içerir.
                </p>
                <div className="mt-5 grid grid-cols-3 gap-3">
                  <Stat label="İncelenecek kalem" value={fmt.num(data.counts.cases)} />
                  <Stat label="Kaynak olay" value={fmt.num(data.counts.events)} />
                  <Stat label="Satın alma belgesi" value={fmt.num(data.counts.purchase_documents)} />
                </div>
                <p className="mt-4 text-xs text-muted">
                  Tam kaynak: {fmt.num(data.provenance.source_cases)} kalem ·{' '}
                  {fmt.num(data.provenance.source_events)} olay. Analiz aşağıdaki örnekleme uygulanır.
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button asChild size="sm" variant="ghost">
                    <a href={data.provenance.source_url} target="_blank" rel="noreferrer noopener">
                      Kaynağı aç <ExternalLink />
                    </a>
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={<Download />}
                    onClick={() => saveJson(data, 'bpi2019-kaynak-orneklem.json')}
                  >
                    Veri setini indir
                  </Button>
                  <Button asChild size="sm" variant="ghost">
                    <a href="#source-records">
                      Kayıtları gör <ArrowDown />
                    </a>
                  </Button>
                </div>
              </div>
              <div className="flex flex-col justify-between gap-5 border-t border-line bg-surface-2/50 p-5 sm:p-6 lg:border-l lg:border-t-0">
                <div>
                  <p className="eyebrow">2 · Canlı analiz</p>
                  <h2 className="mt-3 text-lg font-bold text-ink">Altı süreç kontrolünü çalıştırın</h2>
                  <p className="mt-2 text-sm leading-relaxed text-muted">
                    Sipariş, mal kabul, fatura girişi ve kapatma sırası olay kayıtlarından karşılaştırılır.
                    Sonuçlar her çalıştırmada yeniden hesaplanır.
                  </p>
                </div>
                <div>
                  <label htmlFor="dataset-category" className="mb-2 block text-xs font-semibold text-ink-2">
                    Analiz edilecek akış
                  </label>
                  <select
                    id="dataset-category"
                    className="w-full min-w-0 rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
                    value={category}
                    disabled={run.isPending}
                    onChange={(e) => {
                      setCategory(e.target.value)
                      run.reset()
                    }}
                  >
                    <option value="all">Bütün akışlar</option>
                    {categories.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <p className="mt-2 text-xs text-muted">
                    {selected.length} kalem · {fmt.num(selected.reduce((n, c) => n + c.events.length, 0))}{' '}
                    olay seçili
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="lg"
                  icon={<Play />}
                  loading={run.isPending}
                  disabled={query.isFetching || !selected.length}
                  onClick={() => run.mutate(selected.map((c) => c.case_id))}
                >
                  {run.isPending
                    ? 'Olaylar analiz ediliyor…'
                    : result
                      ? 'Analizi yeniden çalıştır'
                      : 'Veri setini analiz et'}
                </Button>
                <p className="flex items-center gap-2 text-xs text-muted">
                  <ShieldCheck className="size-4 shrink-0 text-brass" /> Bu bilgisayarda çalışır · Kullanıcı
                  dosyalarına yazmaz
                </p>
              </div>
            </div>
            <div className="border-t border-warning/20 bg-warning-soft/40 px-5 py-3 text-xs leading-relaxed text-ink-2">
              <strong>Amaçlı gösterim örneklemi.</strong> İnceleme adayları özellikle dahil edilmiştir; aday
              oranı bütün veri setine genellenmez. Uzman etiketi bulunmadığı için doğruluk oranı hesaplanmaz.
            </div>
          </Card>

          {run.isError && (
            <Notice tone="critical" title="Analiz tamamlanamadı">
              {errorMessage(run.error)} Yeniden çalıştırın; önceki sonuç bu ekranda kullanılmıyor.
            </Notice>
          )}
          {!result && !run.isPending && !run.isError && (
            <Card>
              <EmptyState
                icon={<FileSearch />}
                title="Sonuç görmek için analizi başlatın"
                description="Önceden yazılmış sonuçlar yüklenmez. Seçtiğiniz kalemlerin bütün olayları kontrol edilir; işaretli, işaretsiz ve kapsam dışı kayıtlar birlikte raporlanır."
              />
            </Card>
          )}
          {run.isPending && (
            <Card className="p-6" role="status">
              <p className="text-sm font-semibold text-ink">Kaynak olaylar karşılaştırılıyor…</p>
              <Skeleton className="mt-4 h-24" />
            </Card>
          )}

          {result && (
            <section ref={resultRef} className="scroll-mt-24 space-y-5" aria-labelledby="dataset-results">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="eyebrow">3 · Bulgu ve gerekçesi</p>
                  <h2 id="dataset-results" className="mt-1 text-xl font-bold text-ink">
                    Analiz tamamlandı
                  </h2>
                  <p className="mt-1 text-xs text-muted">
                    {fmt.dateTime(result.executed_at)} · {fmt.num(result.counts.cases)} kalem /{' '}
                    {fmt.num(result.counts.events)} olay yeniden hesaplandı
                  </p>
                </div>
                <Button
                  size="sm"
                  icon={<Download />}
                  onClick={() =>
                    saveJson({ dataset: data, analysis: result }, 'bpi2019-analiz-ve-kanitlar.json')
                  }
                >
                  Analizi kanıtlarıyla indir
                </Button>
              </div>
              <Card className="grid grid-cols-2 gap-5 p-5 md:grid-cols-4">
                <Stat
                  label="İnceleme adayı kalem"
                  value={result.counts.candidates}
                  tone="serious"
                  hint={`${result.counts.findings} süreç bulgusu`}
                />
                <Stat
                  label="İşaret bulunmayan"
                  value={result.counts.no_signal}
                  hint="Normal olduğu doğrulanmadı"
                />
                <Stat
                  label="Kapsam dışı"
                  value={result.counts.excluded}
                  tone="warning"
                  hint="Otomatik karar verilmedi"
                />
                <Stat
                  label="Hesaplanan kontrol"
                  value={result.controls.length}
                  hint="Olay sırası ve kayıt yokluğu"
                />
              </Card>
              <Card className="overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
                  <h3 className="text-sm font-bold text-ink">Bir kalem seçin, kanıtını izleyin</h3>
                  <div className="flex flex-wrap gap-2">
                    <label className="relative">
                      <span className="sr-only">Kalem veya bulgu ara</span>
                      <Search className="absolute left-2.5 top-2.5 size-3.5 text-muted" />
                      <input
                        className="w-48 max-w-full rounded-md border border-line bg-surface py-2 pl-8 pr-2 text-xs"
                        placeholder="Kalem veya bulgu ara"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                      />
                    </label>
                    <select
                      aria-label="Bulgu durumu"
                      className="rounded-md border border-line bg-surface px-2 py-2 text-xs text-ink"
                      value={filter}
                      onChange={(e) => {
                        setFilter(e.target.value)
                        setActive('')
                      }}
                    >
                      <option value="all">Bütün sonuçlar</option>
                      {Object.entries(status).map(([k, s]) => (
                        <option key={k} value={k}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="grid items-start lg:grid-cols-[300px_minmax(0,1fr)]">
                  <div
                    className="max-h-80 overflow-y-auto border-b border-line lg:max-h-[800px] lg:border-b-0"
                    aria-label="Analiz edilen kalemler"
                  >
                    {rows.map((r) => (
                      <button
                        key={r.case_id}
                        type="button"
                        aria-pressed={activeRow?.case_id === r.case_id}
                        onClick={() => setActive(r.case_id)}
                        className={cn(
                          'block w-full border-b border-line px-4 py-4 text-left transition-colors hover:bg-surface-2',
                          activeRow?.case_id === r.case_id &&
                            'bg-brass-soft/60 shadow-[inset_3px_0_var(--brass)]',
                        )}
                      >
                        <span className="font-mono text-xs font-semibold text-ink">{r.case_id}</span>
                        <span className="mt-2 block">
                          <Badge tone={status[r.status].tone}>{status[r.status].label}</Badge>
                        </span>
                        <span className="mt-2 block text-xs leading-relaxed text-muted">
                          {r.findings[0]?.title ??
                            (r.status === 'excluded'
                              ? 'İptal, değişiklik veya eksik başlangıç'
                              : `${r.evaluated_controls.length} kontrol uygulandı`)}
                        </span>
                      </button>
                    ))}
                    {!rows.length && (
                      <p className="p-5 text-sm text-muted">
                        Bu filtrede kalem yok. Durumu değiştirin veya aramayı temizleyin.
                      </p>
                    )}
                  </div>
                  <div className="min-w-0 lg:border-l lg:border-line">
                    {source && activeRow && (
                      <CaseEvidence key={source.case_id} source={source} row={activeRow} />
                    )}
                  </div>
                </div>
              </Card>
              <Card>
                <CardHeader
                  title="Hangi kontrol ne buldu?"
                  description="Bir kalem birden çok kontrolle işaretlenebilir. Uygulanan sayı, o kontrolün akış ve olay koşullarını sağlayan kalemlerdir."
                />
                <div className="overflow-x-auto" tabIndex={0}>
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-line text-xs text-muted">
                        <th className="px-5 py-3">Süreç kontrolü</th>
                        <th className="px-4 py-3">Uygulanan</th>
                        <th className="px-4 py-3">İşaretlenen</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.controls.map((c) => (
                        <tr key={c.id} className="border-b border-line last:border-0">
                          <th className="px-5 py-3 font-medium text-ink-2">{c.title}</th>
                          <td className="tnum px-4 py-3">{c.evaluated}</td>
                          <td className="tnum px-4 py-3 font-semibold text-serious">{c.flagged}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
              <Notice tone="neutral" title="Bu sonuç nasıl okunmalı?">
                <ul className="list-disc space-y-1 pl-4">
                  {result.limitations.map((l) => (
                    <li key={l}>{l}</li>
                  ))}
                </ul>
                <p className="mt-3 break-all font-mono text-[0.6875rem]">
                  Analiz kimliği: {result.analysis_sha256}
                </p>
              </Notice>
            </section>
          )}

          <Card id="source-records" className="scroll-mt-24 overflow-hidden">
            <CardHeader
              eyebrow="Kaynak kayıtlar"
              title="Analize giren kalemler"
              description="Her kalemin bütün olayları indirilen veri setinde bulunur. Aşağıdaki liste kaynak kimliklerini korur."
              actions={
                <Badge tone="good">
                  <Check className="mr-1 size-3" /> Dosya bütünlüğü doğrulandı
                </Badge>
              }
            />
            <div className="max-h-72 overflow-auto" tabIndex={0}>
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-surface-2">
                  <tr>
                    <th className="px-5 py-3">Kalem kimliği</th>
                    <th className="px-4 py-3">Belge</th>
                    <th className="px-4 py-3">Akış</th>
                    <th className="px-4 py-3">Olay</th>
                  </tr>
                </thead>
                <tbody>
                  {selected.map((c) => (
                    <tr key={c.case_id} className="border-t border-line">
                      <td className="whitespace-nowrap px-5 py-2.5 font-mono text-ink">{c.case_id}</td>
                      <td className="px-4 py-2.5 font-mono">{c.purchase_document}</td>
                      <td className="px-4 py-2.5">{c.item_category}</td>
                      <td className="tnum px-4 py-2.5">{c.events.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details className="border-t border-line px-5 py-4 text-xs text-muted">
              <summary className="font-semibold text-ink-2">
                Kaynak, örneklem seçimi ve bütünlük bilgisi
              </summary>
              <div className="mt-3 space-y-3 leading-relaxed">
                <p>
                  {data.provenance.citation} · {data.provenance.license}
                </p>
                <p>{data.provenance.selection}</p>
                <p>{data.provenance.transformations}</p>
                <p className="break-all font-mono">Örneklem SHA-256: {data.input_sha256}</p>
                <p className="break-all font-mono">Özgün XES SHA-256: {data.provenance.source_sha256}</p>
              </div>
            </details>
          </Card>
        </div>
      )}
    </Page>
  )
}
