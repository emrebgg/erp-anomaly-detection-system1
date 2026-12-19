import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, Download, RefreshCw } from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import {
  libraryApi,
  type PerformanceDataset,
  type PerformanceMetrics,
  type PerformanceOutcome,
} from '@/lib/api/library'
import { fullDatasetApi } from '@/lib/api/dataset'
import { errorMessage } from '@/lib/api/client'
import { saveJson, saveText } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { ModelTrial } from './ModelTrial'
import { ModelTrialV5 } from './ModelTrialV5'
import {
  defaultOutcome,
  metricDefinitions,
  modelName,
  outcomes,
  percent,
  performanceCsv,
  sourceKinds,
} from './performanceView'

const stageNames = {
  preparation: 'Veri hazırlama',
  rules: 'Kural',
  ml: 'Makine öğrenmesi',
  process: 'Süreç',
  rag: 'Mevzuat getirme',
  llm: 'LLM açıklaması',
}
const stageState = (state: string) =>
  ({
    completed: 'Çalıştı',
    trained: 'Çalıştı',
    evaluated: 'Çalıştı',
    native_historical_model: 'Çalıştı',
    available_on_selected_case: 'Seçili kayıtta kullanılabilir',
    executed_for_selected_case: 'Seçili kayıtta çalıştı',
    not_requested: 'Çağrılmadı',
    scope_abstention: 'Kapsam doğrulanamadı',
    not_applicable: 'Veride yok',
    described_only: 'Akış özeti',
    failed: 'Başarısız',
    insufficient_reference: 'Geçmiş yetersiz',
    native_process_only: 'Etiketli ML ölçümü yok',
  })[state] ?? 'Ölçüm yok'

function MetricCards({ value }: { value: PerformanceMetrics }) {
  return (
    <div
      className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
      role="region"
      aria-label="Seçili modelin değerlendirme oranları"
    >
      {metricDefinitions.map((m) => (
        <div key={m.key} className="min-w-0 rounded-lg border border-line bg-surface p-4">
          <p className="text-xs font-semibold text-ink-2">{m.label}</p>
          <p className="tnum mt-2 text-2xl font-bold text-ink">{percent(value[m.key])}</p>
          <p className="mt-2 text-xs leading-relaxed text-muted">{m.explanation}</p>
          {value[m.key] == null && (
            <p className="mt-2 text-xs font-semibold text-warning">Bu veriyle oran tanımlanamıyor.</p>
          )}
        </div>
      ))}
    </div>
  )
}

function SelectedResult({ value, runId }: { value: PerformanceDataset; runId: string | null }) {
  const metrics = value.metrics
  const [choice, setChoice] = useState<PerformanceOutcome | null>(null)
  const [offset, setOffset] = useState(0)
  const outcome = choice ?? defaultOutcome(metrics)
  const cases = useQuery({
    queryKey: ['performance-cases', runId, value.source.id, outcome, offset],
    queryFn: ({ signal }) => libraryApi.performanceCases(runId!, value.source.id, outcome, offset, signal),
    enabled: !!runId && value.measurement_state === 'measured',
    retry: 0,
  })
  const candidates = Object.entries(value.model.candidates ?? {})
  return (
    <article className="space-y-5" aria-label="Seçili kaynağın başarım ayrıntısı">
      <Card className="space-y-5 p-4 sm:p-6">
        <header className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="eyebrow">
              {sourceKinds[value.source.kind] ?? value.source.kind} · {value.source.family_id}
            </p>
            <h2 className="mt-2 break-words text-xl font-bold text-ink">{value.source.name}</h2>
            <p className="mt-2 text-sm text-ink-2">{modelName(value.model.method)}</p>
          </div>
          <Button asChild size="sm" variant="ghost">
            <Link
              to={value.source.route ?? `/veri-kutuphanesi?kaynak=${encodeURIComponent(value.source.id)}`}
            >
              Kaynağı ve bulguları aç <ArrowRight />
            </Link>
          </Button>
        </header>
        {!metrics || value.measurement_state !== 'measured' ? (
          <Notice title="Doğruluk ölçülmedi" tone="info">
            {value.reason} Eksik ölçüm sıfır veya yüzde yüz başarı anlamına gelmez.
          </Notice>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3 border-y border-line py-3 text-xs">
              <Badge tone={metrics.target_precision_recall_80_met ? 'good' : 'warning'}>
                {metrics.target_precision_recall_80_met
                  ? 'Kesinlik ve yakalama ≥ %80'
                  : 'Ortak %80 hedefi karşılanmadı'}
              </Badge>
              <span>
                {fmt.num(metrics.labeled_scored_cases)} etiketli değerlendirme ·{' '}
                {fmt.num(metrics.positive_support)} hedef / {fmt.num(metrics.negative_support)} normal etiket
              </span>
            </div>
            <MetricCards value={metrics} />
            <Notice tone="info" title="Genel doğruluğu sınıf dağılımıyla birlikte okuyun">
              Bu kayıtlarda hiç aday işaretlenmese genel doğruluk {percent(metrics.no_alarm_accuracy)} olurdu.
              Modelin hedef kayıtları yakalaması {percent(metrics.recall)}. Nadir hedeflerde yüksek genel
              doğruluk tek başına yeterli değildir.
            </Notice>
            {((metrics.positive_support ?? 0) < 20 ||
              (value.model.partition_group_counts?.evaluation ?? Infinity) < 5) && (
              <Notice tone="warning" title="Değerlendirme desteği sınırlı">
                {fmt.num(metrics.positive_support)} hedef kayıt;{' '}
                {value.model.partition_group_counts?.evaluation ?? 'bilinmeyen sayıda'} ayrı değerlendirme
                grubu. Bağlı satırlar bağımsız deney sayılmaz; yüksek oranlar güçlü genelleme kanıtı değildir.
              </Notice>
            )}
            <div className="grid gap-4 lg:grid-cols-2">
              <section className="space-y-3" aria-label="Karar karşılaştırması">
                <h3 className="text-sm font-bold text-ink">Neyi buldu, neyi kaçırdı?</h3>
                <p className="text-xs text-muted">
                  Bir kutuya basarak o gruptaki kayıtları inceleyin. Hedef/normal, kaynak etiketidir; hukuki
                  hüküm değildir.
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {(['tp', 'fn', 'fp', 'tn'] as const).map((key) => (
                    <button
                      key={key}
                      type="button"
                      aria-pressed={outcome === key}
                      onClick={() => {
                        setChoice(key)
                        setOffset(0)
                      }}
                      className={cn(
                        'min-w-0 rounded-lg border p-4 text-left transition-colors hover:bg-surface-2',
                        outcome === key ? 'border-brass bg-brass-soft/40' : 'border-line',
                      )}
                    >
                      <span className="block text-xs font-semibold text-ink-2">
                        {outcomes[key].title} · {key.toUpperCase()}
                      </span>
                      <strong
                        className={cn(
                          'tnum mt-2 block text-3xl',
                          key === 'fp' || key === 'fn' ? 'text-serious' : 'text-ink',
                        )}
                      >
                        {fmt.num(metrics[key])}
                      </strong>
                      <span className="mt-2 block text-xs leading-relaxed text-muted">
                        {outcomes[key].hint}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
              <section className="min-w-0 space-y-3" aria-label="Etiket ve model kararının kayıtları">
                <h3 className="text-sm font-bold text-ink">
                  {outcomes[outcome].title} · {fmt.num(metrics[outcome])} kayıt
                </h3>
                {cases.isPending && <Skeleton className="h-32" />}
                {cases.isError && (
                  <Notice tone="warning" title="Kayıt kıyası açılamadı">
                    {errorMessage(cases.error)}
                  </Notice>
                )}
                {cases.data && !cases.isError && (
                  <>
                    {!cases.data.rows.length && (
                      <p className="rounded-lg bg-surface-2 p-4 text-sm text-muted">Bu grupta kayıt yok.</p>
                    )}
                    <ul className="max-h-72 space-y-2 overflow-y-auto">
                      {cases.data.rows.map((r) => (
                        <li
                          key={r.case_id}
                          className="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-md bg-surface-2 p-3 text-xs"
                        >
                          <div className="min-w-0">
                            <code className="break-all font-semibold text-ink">{r.case_id}</code>
                            <p className="mt-1 text-muted">
                              Kaynak: {r.label ? 'hedef' : 'normal'} · Model:{' '}
                              {r.predicted ? 'işaretledi' : 'işaretlemedi'}
                            </p>
                          </div>
                          <Link
                            className="font-semibold text-brass underline underline-offset-2"
                            to={`/veri-kutuphanesi?${new URLSearchParams({ kaynak: value.source.id, kayit: r.case_id })}`}
                          >
                            Kaydı aç
                          </Link>
                        </li>
                      ))}
                    </ul>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
                      <span>
                        {cases.data.total
                          ? `${offset + 1}–${offset + cases.data.rows.length} / ${fmt.num(cases.data.total)}`
                          : '0 kayıt'}
                      </span>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={!offset}
                          onClick={() => setOffset(Math.max(0, offset - 20))}
                        >
                          Önceki
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={offset + cases.data.rows.length >= cases.data.total}
                          onClick={() => setOffset(offset + 20)}
                        >
                          Sonraki
                        </Button>
                      </div>
                    </div>
                  </>
                )}
              </section>
            </div>
            {value.baseline && (
              <section className="overflow-x-auto" aria-label="Aynı değerlendirmede taban karşılaştırması" tabIndex={0}>
                <h3 className="mb-3 text-sm font-bold text-ink">
                  Aynı kayıtlarda önceki taban ve seçilen model
                </h3>
                <table className="w-full min-w-[580px] text-left text-xs">
                  <thead>
                    <tr className="text-muted">
                      <th className="py-2">Yöntem</th>
                      <th>Doğruluk</th>
                      <th>Kesinlik</th>
                      <th>Yakalama</th>
                      <th>F1</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ['Etiketsiz Isolation Forest tabanı', value.baseline],
                      [modelName(value.model.method), metrics],
                    ].map(([name, m]) => (
                      <tr key={String(name)} className="border-t border-line">
                        <th className="py-3 font-medium">{String(name)}</th>
                        {(['accuracy', 'precision', 'recall', 'f1'] as const).map((k) => (
                          <td key={k} className="tnum">
                            {percent((m as PerformanceMetrics)[k])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-2 text-xs text-muted">
                  Denetimli model öğrenme etiketlerini kullanır; etiketsiz taban kullanmaz. Karşılaştırma aynı
                  değerlendirme bölümündedir.
                </p>
              </section>
            )}
          </>
        )}
        <details className="rounded-lg border border-line p-3">
          <summary className="cursor-pointer text-xs font-bold text-ink">
            Öğrenme, doğrulama ve değerlendirme ayrımı
          </summary>
          <div className="mt-3 space-y-2 text-xs leading-relaxed text-muted">
            <p>
              {fmt.num(value.model.train_used)} öğrenme · {fmt.num(value.model.calibration_used)} doğrulama ·{' '}
              {fmt.num(value.model.scored_cases)} puanlanan değerlendirme kaydı. Etiketi olmayan{' '}
              {fmt.num(metrics?.unknown_labels_excluded)} değerlendirme kaydı oranlara alınmadı.
            </p>
            {value.model.partition_group_counts && (
              <p>
                Ayrı gruplar: {value.model.partition_group_counts.train} öğrenme /{' '}
                {value.model.partition_group_counts.calibration} doğrulama /{' '}
                {value.model.partition_group_counts.evaluation} değerlendirme.
              </p>
            )}
            <p>
              Model ve eşik doğrulama bölümünde seçildi. Değerlendirme etiketleri seçimde kullanılmadı.
              Gösterilen sonuçlar görülmüş kaynaklarda geliştirme ölçümüdür; yeni bağımsız kör test veya
              gelecek işlem tahmini değildir.
            </p>
            <p>
              Karar eşiği: {value.model.threshold ?? 'yok'}. Model skoru kalibre edilmiş olasılık değildir.
            </p>
            {value.analysis_sha256 && <p className="break-all font-mono">Analiz: {value.analysis_sha256}</p>}
          </div>
        </details>
        {!!candidates.length && (
          <details className="rounded-lg border border-line p-3">
            <summary className="cursor-pointer text-xs font-bold text-ink">
              Denenen modeller · {candidates.length} model/referans adayı
            </summary>
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Bu oranlar model seçimi için kullanılan doğrulama bölümündendir. Yukarıdaki ayrı değerlendirme
              sonuçlarıyla aynı ölçüm değildir.
            </p>
            <div className="mt-3 overflow-x-auto" tabIndex={0}>
              <table
                className="w-full min-w-[650px] text-left text-xs"
                aria-label="Doğrulama bölümündeki model adayları"
              >
                <thead>
                  <tr className="text-muted">
                    <th className="py-2">Model / referans</th>
                    <th>Kesinlik</th>
                    <th>Yakalama</th>
                    <th>F1</th>
                    <th>Sıralama</th>
                  </tr>
                </thead>
                <tbody>
                  {candidates.map(([key, c]) => {
                    const [recipe, name] = key.includes('/') ? key.split('/') : ['', key]
                    return (
                      <tr
                        key={key}
                        className={cn(
                          'border-t border-line',
                          key === value.model.selected_candidate && 'bg-brass-soft/40',
                        )}
                      >
                        <th className="py-3 pr-3 font-medium">
                          {modelName(name)}{' '}
                          {key === value.model.selected_candidate && (
                            <span className="text-brass">· Seçildi</span>
                          )}
                          <span className="mt-1 block text-muted">
                            {recipe === 'group_oof_v3'
                              ? 'Grup dışı referans'
                              : recipe
                                ? 'Öğrenme içi referans'
                                : ''}
                          </span>
                        </th>
                        {[c.precision, c.recall, c.f1, c.average_precision].map((v, i) => (
                          <td key={i} className="tnum">
                            {percent(v)}
                          </td>
                        ))}
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </Card>
      <Card role="region" className="p-4 sm:p-6" aria-label="Başlık kapsamındaki adımların ölçüm durumu">
        <h3 className="text-base font-bold text-ink">Başlık kapsamında ne çalıştı?</h3>
        <p className="mt-2 text-xs text-muted">
          Çalışma durumu ile doğruluk ölçümü ayrı bilgilerdir. Kural, süreç, RAG ve LLM için bağımsız doğruluk
          etiketi yoksa yüzde gösterilmez.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {Object.entries(stageNames).map(([key, name]) => {
            const step = value.coverage[key]
            return (
              <div key={key} className="rounded-lg border border-line p-3">
                <h4 className="text-xs font-bold text-ink">{name}</h4>
                <p className="mt-2 text-xs font-semibold text-brass">
                  {step ? stageState(step.state) : 'Analiz yok'}
                </p>
                <p className="mt-2 text-xs leading-relaxed text-muted">
                  {step?.reason ?? value.reason ?? 'Bu kaynak için sonuç yok.'}
                </p>
                {key === 'llm' && step?.calls != null && (
                  <p className="mt-2 text-xs text-ink-2">
                    {value.llm?.models.join(' · ') || 'Yerel model'} · {value.llm?.cases ?? 0} seçili kayıt ·{' '}
                    {step.calls} çağrı denemesi · {step.accepted ?? 0} kaynak bağı kabulü. Anlam/hukuk
                    doğruluğu ölçülmedi.
                  </p>
                )}
              </div>
            )
          })}
        </div>
      </Card>
    </article>
  )
}

export default function PerformancePage() {
  const [params] = useSearchParams()
  const [selected, setSelected] = useState(params.get('kaynak') ?? '')
  const [showAll, setShowAll] = useState(false)
  const detail = useRef<HTMLElement>(null)
  const view = useQuery({
    queryKey: ['library-performance'],
    queryFn: ({ signal }) => libraryApi.performance(signal),
    retry: 0,
    refetchInterval: (q) => (q.state.data?.state === 'running' ? 1500 : false),
  })
  const bpi = useQuery({
    queryKey: ['performance-bpi-info'],
    queryFn: ({ signal }) => fullDatasetApi.info(signal),
    retry: 0,
  })
  const full = useQuery({
    queryKey: ['performance-bpi-run', bpi.data?.current_job_id],
    queryFn: ({ signal }) => fullDatasetApi.job(bpi.data!.current_job_id!, signal),
    enabled: !!bpi.data?.current_job_id,
    retry: 0,
    refetchInterval: (q) => (q.state.data?.status === 'running' ? 1500 : false),
  })
  const data = view.data
  const measured = data?.datasets.filter((d) => d.measurement_state === 'measured') ?? []
  const rows = showAll ? (data?.datasets ?? []) : measured
  const chosen = data?.datasets.find((d) => d.source.id === selected) ?? measured[0] ?? data?.datasets[0]
  const choose = (id: string) => {
    setSelected(id)
    requestAnimationFrame(() => detail.current?.scrollIntoView({ block: 'start' }))
  }
  const noCompletedLiveAnalysis =
    !!data && data.state !== 'running' && (data.state !== 'completed' || measured.length === 0)
  const liveAnalysis =
    data && !view.isError ? (
      <>
        <div className="grid gap-3 sm:grid-cols-3">
          {[
            [
              'Ölçülen kaynak',
              `${measured.length} / ${data.datasets.length}`,
              'Etiketli, puanlanmış ayrı değerlendirme',
            ],
            [
              'Ortak %80 hedefi',
              measured.length
                ? `${measured.filter((d) => d.metrics?.target_precision_recall_80_met).length} / ${measured.length}`
                : 'Ölçüm yok',
              'Kesinlik ve yakalama birlikte; yeterli sınıf desteği',
            ],
            [
              'Anlam ve hukuk doğruluğu',
              'Ölçülmedi',
              'RAG/LLM kaynak bağı kabulü bu ölçümün yerine geçmez',
            ],
          ].map(([label, number, text]) => (
            <Card key={label} className="p-5">
              <p className="eyebrow">{label}</p>
              <p className="tnum mt-3 text-2xl font-bold text-ink">{number}</p>
              <p className="mt-2 text-xs text-muted">{text}</p>
            </Card>
          ))}
        </div>
        {data.state !== 'completed' && (
          <Notice
            tone={data.state === 'failed' ? 'warning' : 'info'}
            title={data.state === 'running' ? 'Analiz sürüyor' : 'Tamamlanmış çoklu analiz yok'}
          >
            {data.state === 'running'
              ? `${fmt.num(data.processed)} / ${fmt.num(data.total)} girdi. Tamamlanmadan kısmi oran gösterilmez.`
              : (data.error ?? 'Veri kütüphanesinde kaynakları analiz edin; sonuçlar burada görünür.')}
          </Notice>
        )}
        <Card className="overflow-hidden">
          <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line p-4 sm:p-5">
            <div>
              <h2 className="text-lg font-bold text-ink">Veri setlerine göre karşılaştırma</h2>
              <p className="mt-2 text-xs text-muted">
                Yalnız ML kararlarının etiketli değerlendirmesi. Kaynak türleri ve aynı yayının tabloları
                tek bir başarı oranında toplanmaz.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  if (showAll && chosen?.measurement_state !== 'measured')
                    setSelected(measured[0]?.source.id ?? '')
                  setShowAll(!showAll)
                }}
              >
                {showAll ? 'Yalnız ölçülenleri göster' : `Tüm ${data.datasets.length} kaynağı göster`}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => saveJson(data, 'model-basarimi.json')}>
                <Download /> JSON
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  saveText(performanceCsv(data), 'model-basarimi.csv', 'text/csv;charset=utf-8')
                }
              >
                <Download /> CSV
              </Button>
            </div>
          </header>
          <div className="max-h-[32rem] overflow-auto" tabIndex={0}>
            <table
              className="w-full min-w-[900px] text-left text-xs"
              aria-label="Veri seti bazında model başarımı"
            >
              <thead className="sticky top-0 z-10 bg-surface-2">
                <tr className="border-b border-line bg-surface-2 text-muted">
                  <th className="px-4 py-3">Kaynak ve model</th>
                  <th>Doğruluk</th>
                  <th>Kesinlik</th>
                  <th>Yakalama</th>
                  <th>F1</th>
                  <th>Yanlış alarm</th>
                  <th>Kaçırılan</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((d) => (
                  <tr
                    key={d.source.id}
                    className={cn(
                      'border-b border-line',
                      chosen?.source.id === d.source.id && 'bg-brass-soft/30',
                    )}
                  >
                    <th className="max-w-xs px-4 py-4 font-normal">
                      <button
                        type="button"
                        className="text-left font-bold text-ink underline decoration-brass/40 underline-offset-4 hover:text-brass"
                        onClick={() => choose(d.source.id)}
                      >
                        {d.source.name}
                      </button>
                      <span className="mt-1 block text-muted">
                        {sourceKinds[d.source.kind] ?? d.source.kind} · {modelName(d.model.method)}
                      </span>
                    </th>
                    {d.metrics && d.measurement_state === 'measured' ? (
                      <>
                        {[d.metrics.accuracy, d.metrics.precision, d.metrics.recall, d.metrics.f1].map(
                          (n, i) => (
                            <td key={i} className="tnum px-2 font-semibold">
                              {percent(n)}
                            </td>
                          ),
                        )}
                        <td className="tnum px-2 text-serious">{fmt.num(d.metrics.fp)}</td>
                        <td className="tnum px-2 text-serious">{fmt.num(d.metrics.fn)}</td>
                      </>
                    ) : (
                      <td colSpan={6} className="px-2 text-muted">
                        Ölçülmedi · {d.reason}
                      </td>
                    )}
                  </tr>
                ))}
                {!rows.length && (
                  <tr>
                    <td colSpan={7} className="p-6 text-muted">
                      Henüz etiketli model ölçümü yok. Tüm kaynakların durumunu açabilirsiniz.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="px-4 py-3 text-xs text-muted">
            Son çalışma: {fmt.dateTime(data.started_at)}. Bir kaynak adına basarak ayrıntıyı açın.
          </p>
        </Card>
        {chosen && (
          <section ref={detail} className="scroll-mt-24">
            <SelectedResult key={`${data.run_id}:${chosen.source.id}`} value={chosen} runId={data.run_id} />
          </section>
        )}
        <Card role="region" className="space-y-3 p-4 sm:p-6" aria-label="Tam BPI taramasının ölçüm durumu">
          <h2 className="text-base font-bold text-ink">Tam BPI kaynağı · kural taraması</h2>
          {bpi.isError || full.isError ? (
            <Notice tone="warning" title="Tam kaynak durumu alınamadı">
              Tam tarama ekranından kaynağı kontrol edin.
            </Notice>
          ) : full.data?.status === 'completed' && full.data.result ? (
            <p className="text-sm text-ink-2">
              {fmt.num(full.data.result.counts.cases)} kayıt · {fmt.num(full.data.result.counts.events)}{' '}
              olay · {fmt.num(full.data.result.counts.candidates)} inceleme adayı.
            </p>
          ) : (
            <p className="text-sm text-muted">
              {full.data?.status === 'running'
                ? 'Tam tarama sürüyor.'
                : 'Bu açılışta doğrulanmış tamamlanmış tam tarama gösterilmedi.'}
            </p>
          )}
          <p className="text-xs leading-relaxed text-muted">
            Aday sayısı doğruluk oranı değildir. Tam kaynak için bağımsız hedef etiketli ML, kural veya
            hukuk doğruluğu ölçülmedi.
          </p>
          <Button asChild size="sm" variant="ghost">
            <Link to="/tam-veri-analizi">
              Tam kaynak ve olay kanıtını aç <ArrowRight />
            </Link>
          </Button>
        </Card>
      </>
    ) : null
  return (
    <Page wide>
      <PageHeader
        title="Model başarımı"
        lead="Her veri setinde doğru kararları, yanlış alarmları ve kaçırılan kayıtları görün. Kaynak etiketi ile hukuki sonuç ayrı tutulur."
        actions={
          <>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                void view.refetch()
                void bpi.refetch()
              }}
              disabled={view.isFetching}
            >
              <RefreshCw /> Yenile
            </Button>
            <Button asChild size="sm">
              <Link to="/veri-kutuphanesi">
                Veri setlerini analiz et <ArrowRight />
              </Link>
            </Button>
            <Button asChild size="sm" variant="ghost">
              <a href="#model-deneyi">Yeni modelleri karşılaştır</a>
            </Button>
            <Button asChild size="sm" variant="ghost">
              <Link to="/arastirma-masasi">Hatalar, uzman incelemesi ve sunum</Link>
            </Button>
          </>
        }
      />
      {view.isPending && <Skeleton className="h-72" />}
      {view.isError && (
        <Notice tone="critical" title="Başarım sonuçları gösterilemedi">
          {errorMessage(view.error)} Eski veya tamamlanmamış oranlar gösterilmedi.
        </Notice>
      )}
      {data && !view.isError && (
        <div className="space-y-6">
          {noCompletedLiveAnalysis ? (
            <>
              <Notice tone="info" title="Kayıtlı ölçüm sonuçları">
                Bu kurulumda yeni bir çoklu analiz çalıştırılmadı. Aşağıda, sabitlenmiş eğitim/doğrulama
                ayrımıyla elde edilen ve sürümle gelen dondurulmuş sonuçlar gösteriliyor. Yeni analiz için
                Veri kütüphanesi&apos;ni kullanabilirsiniz.
              </Notice>
              <ModelTrialV5 />
              <details className="rounded-lg border border-line bg-surface p-4">
                <summary className="cursor-pointer text-sm font-bold text-ink">
                  Canlı analiz durumu (bu kurulum)
                </summary>
                <div className="mt-4 space-y-6">{liveAnalysis}</div>
              </details>
            </>
          ) : (
            <>
              {liveAnalysis}
              <ModelTrialV5 />
            </>
          )}
          <ModelTrial />
          <details className="rounded-lg border border-line bg-surface p-4">
            <summary className="cursor-pointer text-sm font-bold text-ink">
              Oranların anlamı ve hesapları
            </summary>
            <dl className="mt-4 grid gap-4 md:grid-cols-2">
              {metricDefinitions.map((m) => (
                <div key={m.key}>
                  <dt className="text-xs font-bold text-ink">
                    {m.label} · {m.term}
                  </dt>
                  <dd className="mt-1 text-xs leading-relaxed text-muted">
                    {m.explanation}
                    <code className="mt-1 block break-words">{m.formula}</code>
                  </dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-xs text-muted">
              Paydası sıfır olan oran — olarak gösterilir. Sıfır başarı olarak yorumlanmaz.
            </p>
            <p className="mt-3 text-xs">
              {data.metric_references.map((url, i) => (
                <a
                  key={url}
                  className="mr-4 text-brass underline"
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {i ? 'Dengeli doğruluk tanımı' : 'Doğruluk, kesinlik ve yakalama tanımları'}
                </a>
              ))}
            </p>
          </details>
        </div>
      )}
    </Page>
  )
}
