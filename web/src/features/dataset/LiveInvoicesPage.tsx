import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { liveInvoicesApi as api, type LiveInvoiceKind, type LiveInvoiceRecord } from '@/lib/api/liveInvoices'
import { errorMessage } from '@/lib/api/client'
import { saveJson } from '@/lib/download'
import { liveInvoiceLabels } from './liveInvoiceLabels'
import PrepareWorkflow from '@/features/invoiceWorkflow/PrepareWorkflow'

const rate = (v: number | null) =>
  v === null ? 'Tanımsız' : `%${(v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2 })}`
const text = (v: unknown) => (v === null || v === undefined ? 'Eksik' : String(v))
const outcome = { tp: 'Bulunan hedef', fp: 'Yanlış alarm', fn: 'Kaçırılan hedef', tn: 'Doğru ayrılan normal' }
const count = (n: number) => n.toLocaleString('tr-TR')
const inputClass = 'rounded-md border border-line bg-surface px-3 py-2 text-sm'

function Detail({ value }: { value: LiveInvoiceRecord }) {
  return (
    <Card className="min-w-0 space-y-5 p-5" aria-label="Canlı işlem gerekçesi">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-ink-2">İşlem gerekçesi</p>
          <h2 className="mt-1 break-all font-bold">{text(value.record.transaction_id)}</h2>
        </div>
        <Button variant="secondary" onClick={() => saveJson(value, 'canli-islem-kaniti.json')}>
          İşlem kanıtını indir
        </Button>
      </div>
      <Notice
        tone={value.predicted ? 'warning' : 'info'}
        title={value.predicted ? 'İnceleme adayı' : 'Skor eşik altında'}
      >
        Model skoru {value.score.toFixed(8)} {value.predicted ? '≥' : '<'} sabit eşik{' '}
        {value.threshold.toFixed(8)}.
        {value.source_label !== null &&
          ` Yayıncı üreticisinin ayrı etiketi: ${value.source_label ? 'enjekte edilmiş hedef' : 'normal'}.`}
      </Notice>
      <dl className="grid gap-3 sm:grid-cols-2">
        {value.context.map((c) => (
          <div key={c.label} className="border-b border-line pb-2">
            <dt className="text-xs text-ink-2">{c.label}</dt>
            <dd className="mt-1 break-all font-semibold">{text(c.value)}</dd>
          </div>
        ))}
      </dl>
      <div>
        <h3 className="mb-2 font-bold">Daha önceki eş işlemler</h3>
        {value.references.length === 0 ? (
          <p className="text-sm text-ink-2">
            Bu dosyada uygun daha eski eş işlem bulunmadı. Eksik geçmiş, normal işlem kanıtı sayılmaz.
          </p>
        ) : (
          value.references.map((r) => (
            <div key={text(r.transaction_id)} className="mt-2 rounded-md border border-line p-3 text-sm">
              <p className="break-all font-semibold">{text(r.transaction_id)}</p>
              <p>
                {new Date(Number(r.timestamp) * 1000).toISOString()} · Tutar: {text(r.amount)} · Vade:{' '}
                {text(r.payment_terms_days)}
              </p>
              <p className="break-all">Hesap: {text(r.supplier_bank_account)}</p>
            </div>
          ))
        )}
      </div>
      <div>
        <h3 className="font-bold">Skor hangi girdilere duyarlı?</h3>
        <p className="my-2 text-sm text-ink-2">
          Tek bir hesaplanmış özelliği eğitim ortancasına veya en sık kategoriye getirip modeli yeniden
          çalıştırıyoruz. Diğer 73 özellik sabit. Farklar toplanamaz; SHAP katkısı değildir.
        </p>
        <div className="space-y-2">
          {value.sensitivity.map((s) => (
            <div key={s.feature} className="rounded-md border border-line p-3 text-sm">
              <p className="break-words font-semibold">{liveInvoiceLabels[s.feature] ?? s.feature}</p>
              <p className="mt-1 break-words">
                Gözlenen: {text(s.observed)} · Karşılaştırma: {text(s.baseline)}
              </p>
              <p>
                Karşılaştırma skoru: {s.score_if_baseline.toFixed(8)} · Skor farkı:{' '}
                {s.score_difference.toFixed(8)}
              </p>
            </div>
          ))}
        </div>
      </div>
      <Notice tone="info" title="Yorum sınırı">
        {value.explanation_limit}
      </Notice>
      <details>
        <summary className="cursor-pointer text-sm font-semibold">
          Kaynak kaydı ve 74 model girdisini göster
        </summary>
        <pre className="mt-2 max-h-96 overflow-auto rounded-md bg-surface-2 p-3 text-xs">
          {JSON.stringify({ record: value.record, features: value.features }, null, 2)}
        </pre>
      </details>
    </Card>
  )
}

export default function LiveInvoicesPage() {
  const [params, setParams] = useSearchParams()
  const info = useQuery({
    queryKey: ['live-invoices', 'info'],
    queryFn: ({ signal }) => api.info(signal),
    retry: false,
  })
  const runId = params.get('calisma')
  const [kind, setKind] = useState<LiveInvoiceKind>('candidate')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const [upload, setUpload] = useState<Record<string, unknown>[] | null>(null)
  const [fileName, setFileName] = useState('')
  const [fileError, setFileError] = useState('')
  const fileVersion = useRef(0)
  const start = useMutation({
    mutationFn: (records: Record<string, unknown>[] | null) =>
      records ? api.startUpload(records) : api.startDemo(),
    onMutate: () => {
      setParams({})
      setSelected(null)
      setOffset(0)
      setKind('candidate')
    },
    onSuccess: (r) => setParams({ calisma: r.run_id }),
  })
  const run = useQuery({
    queryKey: ['live-invoices', runId],
    enabled: !!runId,
    queryFn: ({ signal }) => api.run(runId!, signal),
    retry: false,
    refetchInterval: (q) => (q.state.data?.status === 'running' ? 1000 : false),
  })
  const ready = !info.isError && info.data?.state === 'ready'
  const completed = ready && !!runId && !run.isError && run.data?.status === 'completed'
  const busy = start.isPending || (!!runId && !run.isError && (!run.data || run.data.status === 'running'))
  const rows = useQuery({
    queryKey: ['live-invoices', runId, 'rows', kind, offset],
    enabled: completed,
    queryFn: ({ signal }) => api.rows(runId!, kind, offset, 30, signal),
    retry: false,
  })
  const detail = useQuery({
    queryKey: ['live-invoices', runId, 'record', selected],
    enabled: completed && !!selected,
    queryFn: ({ signal }) => api.record(runId!, selected!, signal),
    retry: false,
  })
  const summary = completed ? run.data?.summary : undefined
  const error = start.error || run.error || rows.error || detail.error

  async function readFile(file: File | undefined) {
    const version = ++fileVersion.current
    setUpload(null)
    setFileError('')
    setFileName('')
    if (!file) return
    try {
      if (file.size > (info.data?.limits.max_bytes ?? 67108864))
        throw new Error('Dosya 64 MB sınırını aşıyor.')
      const value: unknown = JSON.parse(await file.text())
      if (
        !Array.isArray(value) ||
        value.length < 1 ||
        value.length > 100000 ||
        !value.every((r) => r && typeof r === 'object' && !Array.isArray(r))
      ) {
        throw new Error('Dosya 1–100.000 işlem içeren JSON dizisi olmalı. Şablonu indirip doldurun.')
      }
      if (version === fileVersion.current) {
        setUpload(value)
        setFileName(file.name)
      }
    } catch (e) {
      if (version === fileVersion.current) setFileError(e instanceof Error ? e.message : 'Dosya okunamadı.')
    }
  }

  return (
    <Page wide>
      <PageHeader
        eyebrow="Çalışan model"
        title="Canlı fatura analizi"
        lead="Veriyi şimdi puanlayın; bulunan ve kaçırılan kayıtları işlem geçmişiyle inceleyin."
      />
      <div className="space-y-5">
        <Notice tone="warning" title="Sentetik B2B modeli · gerçek şirket doğrulaması yok">
          Model yalnız aynı üreticiyle üretilmiş sentetik faturalarda doğrulandı. Yüklediğiniz şirkette aynı
          başarı beklenemez. Skor inceleme önceliğidir; kalibre edilmiş suistimal olasılığı veya hukuki karar
          değildir.
          <Link className="ml-1 underline" to="/arastirma-masasi?bolum=yeni-veri">
            300 bin işlemdeki bağımsız ağ ölçümlerini aç
          </Link>
          .
        </Notice>
        {info.isPending ? (
          <Skeleton className="h-24" />
        ) : !ready ? (
          <Notice tone="critical" title="Canlı analiz hazır değil">
            {info.error ? errorMessage(info.error) : info.data?.reason}
            <Button variant="secondary" onClick={() => void info.refetch()}>
              Yeniden denetle
            </Button>
          </Notice>
        ) : (
          <Card className="space-y-4 p-5">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="font-bold">Donmuş model hazır</h2>
              <Badge tone="good">Yeni eğitim yapılmaz</Badge>
            </div>
            <p className="text-sm text-ink-2">
              Çok ağlı CatBoost · 1.000 ağaç · 74 girdi. Sabit karar eşiği:{' '}
              {info.data!.model.threshold.toFixed(8)}. İşlem yalnız bu dosyadaki daha eski kayıtları kullanır;
              aynı zamandaki kayıtlar birbirini görmez.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button disabled={busy} onClick={() => start.mutate(null)}>
                100 bin işlemi şimdi analiz et
              </Button>
              <a className="self-center text-sm underline" href={api.templateUrl()} download>
                JSON şablonunu indir
              </a>
            </div>
            <p className="text-xs text-ink-2">
              Gösterim, önceden belirlenmiş ilk yeni ağın tüm satırlarını yeniden hesaplar. Hazır sonuç
              yüklemez. Bu ağ araştırmada daha önce ölçüldü; burada sonucu yeniden üretiyoruz. Kaynak:{' '}
              <a className="underline" href={info.data!.demo.source_url} target="_blank" rel="noreferrer">
                SynB2B / Abhishek Sharma
              </a>{' '}
              · {info.data!.demo.license}.
            </p>
            <div className="border-t border-line pt-4">
              <label className="block text-sm font-semibold" htmlFor="invoice-upload">
                Kendi işlem geçmişini yükle (JSON, en fazla 100.000 kayıt / 64 MB)
              </label>
              <input
                id="invoice-upload"
                className="mt-2 block w-full min-w-0 text-sm"
                type="file"
                accept=".json,application/json"
                disabled={busy}
                onChange={(e) => void readFile(e.target.files?.[0])}
              />
              {fileError && (
                <p className="mt-2 text-sm text-critical" role="alert">
                  {fileError}
                </p>
              )}
              {upload && (
                <p className="mt-2 break-all text-sm">
                  {fileName} · {count(upload.length)} işlem hazır
                </p>
              )}
              <Button
                className="mt-3"
                variant="secondary"
                disabled={!upload || busy}
                onClick={() => start.mutate(upload)}
              >
                Yüklediğim veriyi analiz et
              </Button>
              <p className="mt-2 text-xs text-ink-2">
                Etiket, senaryo ve bilinmeyen sütunlar kabul edilmez. Geçmiş eksikse skor değişebilir. Sonuç
                yalnız bu açılışın belleğinde tutulur; yeni çalışma öncekinin yerini alır. Kapatmadan indirin.
              </p>
              <p className="mt-2 text-xs text-muted">
                Türk kamu satın alma Excel/JSON kayıtlarında mevzuat RAG ve LLM incelemesi için{' '}
                <Link className="font-semibold text-brass underline" to="/satin-alma-inceleme">
                  Satın alma incelemeyi
                </Link>{' '}
                açın.
              </p>
            </div>
            <details>
              <summary className="cursor-pointer text-xs font-semibold">Model kimliği</summary>
              <p className="mt-2 break-all font-mono text-xs">{info.data!.model.model_sha256}</p>
            </details>
          </Card>
        )}
        {busy && (
          <Card className="space-y-3 p-5" role="status">
            <p className="font-bold">{run.data?.stage ?? 'Analiz başlatılıyor'}</p>
            <p className="text-sm">
              {count(run.data?.processed ?? 0)} / {count(run.data?.total ?? upload?.length ?? 100000)} işlem ·
              Hesaplama sürüyor, pencereyi açık tutun.
            </p>
            <progress
              className="w-full accent-brass"
              aria-label="Canlı analiz ilerlemesi"
              max={run.data?.total ?? 100000}
              value={run.data?.processed ?? 0}
            />
          </Card>
        )}
        {error && (
          <Notice tone="critical" title="İşlem tamamlanamadı">
            {errorMessage(error)}
          </Notice>
        )}
        {run.data?.status === 'failed' && (
          <Notice tone="critical" title="Analiz başarısız">
            {run.data.error}
          </Notice>
        )}
        {summary && (
          <>
            <PrepareWorkflow runId={runId!} candidates={summary.candidates} selected={selected} />
            <Card className="space-y-4 p-5" aria-label="Canlı analiz sonucu">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-bold">Şimdi hesaplanan sonuç</h2>
                <a className="text-sm underline" href={api.exportUrl(runId!)} download>
                  Tüm sonuçları ve girdiyi indir
                </a>
              </div>
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-xs text-ink-2">İncelenen işlem</p>
                  <p className="text-2xl font-bold">{count(summary.records)}</p>
                </div>
                <div>
                  <p className="text-xs text-ink-2">İnceleme adayı</p>
                  <p className="text-2xl font-bold">{count(summary.candidates)}</p>
                </div>
                <div>
                  <p className="text-xs text-ink-2">Hesaplama süresi</p>
                  <p className="text-2xl font-bold">{summary.elapsed_seconds.toFixed(1)} sn</p>
                </div>
              </div>
              <p className="text-sm text-ink-2">
                {count(summary.cold_start)} kayıtta önceki alıcı–tedarikçi işlemi yok. Eşik altındaki kayıtlar
                da kaçırılmış hedef içerebilir.
              </p>
              {summary.metrics ? (
                <div className="space-y-3" aria-label="Bu çalışmanın ölçülen başarımı">
                  <div className="grid gap-3 sm:grid-cols-4">
                    {(
                      [
                        ['Alarm isabeti', summary.metrics.precision],
                        ['Hedef yakalama', summary.metrics.recall],
                        ['F1', summary.metrics.f1],
                        ['Doğruluk', summary.metrics.accuracy],
                      ] as const
                    ).map(([label, value]) => (
                      <div key={label}>
                        <p className="text-xs text-ink-2">{label}</p>
                        <p className="text-xl font-bold">{rate(value)}</p>
                      </div>
                    ))}
                  </div>
                  <p className="text-sm">
                    Bulunan hedef: {summary.metrics.tp} · Yanlış alarm: {summary.metrics.fp} · Kaçırılan
                    hedef: {summary.metrics.fn} · Doğru normal: {summary.metrics.tn}
                  </p>
                  <p className="text-xs text-ink-2">
                    Hiç alarm vermeyen karşılaştırma: doğruluk{' '}
                    {rate((summary.metrics.tn + summary.metrics.fp) / summary.records)}, hedef yakalama %0.
                    Genel doğruluğu tek başına başarı saymayın.
                  </p>
                </div>
              ) : (
                <Notice tone="info" title="Başarı ölçülmedi">
                  Yüklediğiniz veride doğrulanmış hedef etiketi yok. Doğruluk, isabet ve yakalama yüzdesi
                  üretilmez.
                </Notice>
              )}
              <p className="text-xs text-ink-2">{summary.evaluation_scope}</p>
              <details>
                <summary className="cursor-pointer text-xs font-semibold">Girdi ve model kimliği</summary>
                <p className="mt-2 break-all font-mono text-xs">
                  Girdi: {summary.input_sha256}
                  <br />
                  Model: {summary.model_sha256}
                </p>
              </details>
            </Card>
            <Card className="min-w-0 space-y-4 p-5" aria-label="Canlı işlem listesi">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="font-bold">İşlemleri incele</h2>
                <select
                  aria-label="Canlı işlem filtresi"
                  className={inputClass}
                  value={kind}
                  onChange={(e) => {
                    setKind(e.target.value as LiveInvoiceKind)
                    setOffset(0)
                    setSelected(null)
                  }}
                >
                  <option value="candidate">İnceleme adayları</option>
                  <option value="low_score">Eşik altındaki işlemler</option>
                  <option value="all">Tüm işlemler</option>
                  {summary.metrics && (
                    <>
                      <option value="tp">Bulunan hedefler</option>
                      <option value="fp">Yanlış alarmlar</option>
                      <option value="fn">Kaçırılan hedefler</option>
                      <option value="tn">Doğru ayrılan normaller</option>
                    </>
                  )}
                </select>
              </div>
              {rows.isPending ? (
                <Skeleton className="h-24" />
              ) : (
                !rows.isError &&
                rows.data && (
                  <>
                    <p className="text-sm text-ink-2">
                      {count(rows.data.total)} işlem · {offset + (rows.data.total ? 1 : 0)}–
                      {Math.min(offset + 30, rows.data.total)}
                    </p>
                    <div className="overflow-x-auto" tabIndex={0}>
                      <table className="w-full min-w-[640px] text-left text-sm">
                        <thead>
                          <tr className="border-b border-line">
                            <th className="p-2">İşlem</th>
                            <th className="p-2">Skor</th>
                            <th className="p-2">Ayrı hedef etiketi</th>
                            <th className="p-2">Tutar</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.data.rows.map((r) => (
                            <tr key={r.id} className="border-b border-line">
                              <td className="min-w-64 max-w-96 p-2">
                                <button
                                  className="break-all text-left font-semibold underline"
                                  onClick={() => setSelected(r.id)}
                                >
                                  {r.id}
                                </button>
                              </td>
                              <td className="p-2 font-mono">{r.score.toFixed(6)}</td>
                              <td className="p-2">{r.outcome ? outcome[r.outcome] : 'Etiket yok'}</td>
                              <td className="p-2">{text(r.amount)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {!rows.data.total && <p className="text-sm text-ink-2">Bu filtrede işlem yok.</p>}
                    <div className="flex gap-3">
                      <Button
                        variant="secondary"
                        disabled={offset === 0}
                        onClick={() => {
                          setOffset(Math.max(0, offset - 30))
                          setSelected(null)
                        }}
                      >
                        Önceki
                      </Button>
                      <Button
                        variant="secondary"
                        disabled={offset + 30 >= rows.data.total}
                        onClick={() => {
                          setOffset(offset + 30)
                          setSelected(null)
                        }}
                      >
                        Sonraki
                      </Button>
                    </div>
                  </>
                )
              )}
            </Card>
            {selected &&
              (detail.isPending ? (
                <Skeleton className="h-32" />
              ) : !detail.isError && detail.data ? (
                <Detail value={detail.data} />
              ) : null)}
          </>
        )}
      </div>
    </Page>
  )
}
