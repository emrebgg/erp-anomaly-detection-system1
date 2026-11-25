import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { invoiceWorkflowApi as api } from '@/lib/api/invoiceWorkflow'
import { errorMessage } from '@/lib/api/client'
import SavedDossier from './SavedDossier'

const label = (v: string) =>
  ({
    completed: 'Tamamlandı',
    preparing: 'Hazırlanıyor',
    failed: 'Başarısız',
    interrupted: 'Yarım kaldı',
    accepted: 'Yanıt kaydedildi',
    not_requested: 'Çağrılmadı',
    pending: 'İnceleme bekliyor',
    self_reported_form_complete: 'Form dolduruldu',
    running: 'Çalışıyor',
    cancelling: 'Durduruluyor',
    cancelled: 'Durduruldu',
  })[v] ?? v
const classes = 'rounded-md border border-line bg-surface p-2 text-sm'
const n = (v: number) => v.toLocaleString('tr-TR')

export default function InvoiceDossiersPage() {
  const [params, setParams] = useSearchParams()
  const client = useQueryClient()
  const [offset, setOffset] = useState(0)
  const [count, setCount] = useState(10)
  const [retry, setRetry] = useState(false)
  const index = useQuery({
    queryKey: ['invoice-workflow', 'index'],
    queryFn: ({ signal }) => api.index(signal),
    staleTime: 0,
    retry: false,
    refetchInterval: (q) => (q.state.data?.preparing_run_id ? 1000 : false),
  })
  const runId = params.get('tarama') ?? index.data?.runs[0]?.id ?? null
  const exists = !!index.data?.runs.some((r) => r.id === runId)
  const summary = useQuery({
    queryKey: ['invoice-workflow', runId, 'summary'],
    enabled: !!runId && exists,
    queryFn: ({ signal }) => api.summary(runId!, signal),
    retry: false,
    staleTime: 0,
    refetchInterval: (q) =>
      index.data?.preparing_run_id === runId ||
      q.state.data?.state === 'preparing' ||
      q.state.data?.jobs.some((j) => ['running', 'cancelling'].includes(j.status))
        ? 1000
        : false,
  })
  const value = !index.isError && !summary.isError ? summary.data : undefined
  const active = value?.jobs.find((j) => ['running', 'cancelling'].includes(j.status))
  const records = useQuery({
    queryKey: ['invoice-workflow', runId, 'records', offset],
    enabled: !!value?.dossiers,
    queryFn: ({ signal }) => api.records(runId!, offset, signal),
    retry: false,
    refetchInterval: value?.state === 'preparing' || active ? 1000 : false,
  })
  const selected = params.get('kayit') ?? records.data?.rows[0]?.record_id ?? null
  const detail = useQuery({
    queryKey: ['invoice-workflow', runId, 'record', selected, value?.llm_accepted, value?.llm_failed],
    enabled: !!value && !!selected,
    queryFn: ({ signal }) => api.record(runId!, selected!, signal),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ['invoice-workflow', runId] })
    void index.refetch()
  }
  const generate = useMutation({
    mutationFn: ({ ids, all }: { ids?: string[]; all?: boolean }) =>
      api.drafts(
        runId!,
        all ? Math.min(5000, value!.dossiers) : ids ? 1 : count,
        ids ?? null,
        retry || !!ids,
      ),
    onSuccess: refresh,
  })
  const cancel = useMutation({ mutationFn: (id: string) => api.cancel(id), onSuccess: refresh })
  const resume = useMutation({ mutationFn: () => api.prepare(runId!, [], value?.title), onSuccess: refresh })
  const dossier = !detail.isError && value ? detail.data : undefined
  const error =
    index.error ||
    summary.error ||
    records.error ||
    detail.error ||
    generate.error ||
    cancel.error ||
    resume.error
  return (
    <Page wide>
      <PageHeader
        eyebrow="Kanıt → kapsam → gerekçe → insan → rapor"
        title="Fatura inceleme dosyaları"
        lead="Canlı bulguları bu bilgisayarda saklayın; her aşamanın gerçek durumunu takip edin."
        actions={
          <Button asChild variant="secondary">
            <Link
              to={
                runId ? `/canli-fatura-analizi?calisma=${encodeURIComponent(runId)}` : '/canli-fatura-analizi'
              }
            >
              Canlı analize dön
            </Link>
          </Button>
        }
      />
      <div className="space-y-5">
        <Button asChild variant="secondary"><Link to={runId ? `/arastirmaci-kontrolu?tarama=${encodeURIComponent(runId)}` : '/arastirmaci-kontrolu'}>40 örnek ve araştırmacı kontrolü</Link></Button>
        <Notice tone="warning" title="Sentetik model alanı · insan incelemesi gerekir">
          Doğrulanmış kurum ve işlem bağlamı bulunmayan faturaya kanun maddesi bağlanmaz. Yerel modelin metni
          taslaktır; insan formu uzman kimliğini veya hukuk/anlam doğruluğunu doğrulamaz.
        </Notice>
        {index.data?.preparation_error && (
          <Notice tone="critical" title="Paket saklanamadı">
            {index.data.preparation_error.message}
          </Notice>
        )}
        {error && (
          <Notice tone="critical" title="İnceleme akışı tamamlanamadı">
            {errorMessage(error)}
          </Notice>
        )}
        {index.isPending ? (
          <Skeleton className="h-24" />
        ) : !index.isError && !index.data?.available ? (
          <Notice tone="critical" title="Saklama alanı kullanılamıyor">
            Uygulamanın veri klasörünü kontrol edin.
          </Notice>
        ) : (
          !index.isError && (
            <Card className="space-y-3 p-5">
              <label className="block text-sm font-semibold">
                Saklanan tarama
                <select
                  className={classes + ' mt-2 w-full'}
                  aria-label="Saklanan fatura taraması"
                  value={exists ? runId! : ''}
                  onChange={(e) => {
                    setOffset(0)
                    setParams({ tarama: e.target.value })
                  }}
                >
                  <option value="">Bir tarama seçin</option>
                  {index.data?.runs.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title} · {r.created_at.slice(0, 10)} · {n(r.processed)} dosya
                    </option>
                  ))}
                </select>
              </label>
              {!index.data?.runs.length && !index.data?.preparing_run_id && (
                <p className="text-sm text-ink-2">
                  Henüz saklanan fatura incelemesi yok. Canlı analiz sonucundan adayların inceleme dosyalarını
                  hazırlayın.
                </p>
              )}
              {index.data?.preparing_run_id && !exists && (
                <p role="status" className="text-sm">
                  Taramanın girdisi ve model kanıtı saklanıyor; pencereyi açık tutun.
                </p>
              )}
            </Card>
          )
        )}
        {value && (
          <>
            <Card className="space-y-4 p-5" aria-label="Fatura inceleme aşamaları">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <h2 className="font-bold">{value.title}</h2>
                <Badge tone={value.state === 'completed' ? 'good' : 'warning'}>
                  {value.state === 'completed' ? 'Kanıt paketi hazır' : label(value.state)}
                </Badge>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {(
                  [
                    ['Modelle taranan işlem', value.scan.records],
                    ['Modelin seçtiği aday', value.scan.candidates],
                    ['Hazırlanan kanıt dosyası', value.dossiers],
                    ['Mevzuat kapsamı doğrulanamayan', value.legal_scope_abstentions],
                    ['Kaydedilen model gerekçesi', value.llm_accepted],
                    ['Başarısız gerekçe denemesi', value.llm_failed],
                    ['Doldurulan insan formu', value.human_complete],
                    ['Raporlanabilir taslak', value.reports_available],
                  ] as const
                ).map(([title, number]) => (
                  <div key={title}>
                    <p className="text-xs text-ink-2">{title}</p>
                    <p className="mt-1 text-2xl font-bold">{n(number)}</p>
                  </div>
                ))}
              </div>
              <p className="text-sm text-ink-2">
                Kanıt hazırlamak, model çağrısının veya insan incelemesinin tamamlandığı anlamına gelmez.
                Saklanan dosyaların {n(value.model_candidate_dossiers)} tanesi model adayı,
                {' '}{n(value.manual_review_dossiers)} tanesi araştırma veya elle seçilen eşik altı kayıttır.
                Mevzuat eşleşmesi: {value.rag_retrieved}. Genel doğruluk, gerekçenin hukuk veya anlam
                doğruluğu değildir.
              </p>
              {value.state === 'preparing' && (
                <div role="status">
                  <p className="text-sm">
                    Kanıt ve kapsam hazırlanıyor: {n(value.processed)} / {n(value.total)}
                  </p>
                  <progress
                    aria-label="İnceleme paketi ilerlemesi"
                    className="w-full"
                    max={Math.max(1, value.total)}
                    value={value.processed}
                  />
                </div>
              )}
              {value.error && (
                <Notice tone="warning" title="Hazırlama tamamlanmadı">
                  {value.error}
                </Notice>
              )}
              {['interrupted', 'failed'].includes(value.state) && (
                <Button disabled={resume.isPending} onClick={() => resume.mutate()}>
                  Paket hazırlamayı sürdür
                </Button>
              )}
              <a className="inline-block text-sm underline" href={api.export(runId!)} download>
                Bütün inceleme dosyalarını indir
              </a>
            </Card>
            <Card className="space-y-4 p-5" aria-label="Yerel model gerekçe sırası">
              <h2 className="font-bold">Yerel modelle yazılı gerekçe</h2>
              <p className="text-sm text-ink-2">
                Her kayıt için gerçek yerel model çağrısı yapılır ve ham yanıt saklanır. Tamamlananlar yeniden
                çağrılmaz. Tüm sıra uzun sürebilir; durdurup daha sonra bekleyenlerle sürdürebilirsiniz.
              </p>
              <div className="flex flex-wrap items-end gap-3">
                <label className="text-sm">
                  Bu turdaki kayıt sayısı
                  <input
                    aria-label="Gerekçe turundaki kayıt sayısı"
                    className={classes + ' ml-2 w-24'}
                    type="number"
                    min={1}
                    max={Math.max(1, value.dossiers)}
                    value={count}
                    onChange={(e) => setCount(Number(e.target.value))}
                  />
                </label>
                <Button
                  disabled={
                    !!active ||
                    generate.isPending ||
                    value.state !== 'completed' ||
                    !Number.isInteger(count) ||
                    count < 1 ||
                    count > 5000 ||
                    !value.dossiers
                  }
                  onClick={() => generate.mutate({})}
                >
                  Sıradaki kayıtları açıkla
                </Button>
                <Button
                  variant="secondary"
                  disabled={!!active || generate.isPending || !value.dossiers || value.state !== 'completed'}
                  onClick={() => generate.mutate({ all: true })}
                >
                  {value.dossiers > 5000 ? 'İlk 5.000 bekleyeni sıraya al' : 'Bekleyenlerin tümünü sıraya al'}
                </Button>
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={retry} onChange={(e) => setRetry(e.target.checked)} />
                Başarısız yanıtları yeniden dene (kayıt başına en fazla üç deneme)
              </label>
              {active && (
                <div role="status" className="space-y-2">
                  <p>{active.stage}</p>
                  <p className="text-sm">
                    {n(active.processed)} / {n(active.total)} · Kaydedilen: {active.accepted} · Başarısız:{' '}
                    {active.failed}
                  </p>
                  <progress
                    className="w-full"
                    aria-label="Yerel model sıra ilerlemesi"
                    max={active.total}
                    value={active.processed}
                  />
                  <Button
                    variant="secondary"
                    disabled={active.status === 'cancelling' || cancel.isPending}
                    onClick={() => cancel.mutate(active.id)}
                  >
                    Geçerli gerekçe bitince durdur
                  </Button>
                </div>
              )}
              {!active && value.jobs[0] && (
                <p className="text-sm text-ink-2">
                  Son sıra: {label(value.jobs[0].status)} · {value.jobs[0].processed}/{value.jobs[0].total}{' '}
                  işlendi; {value.jobs[0].accepted} yanıt kaydedildi, {value.jobs[0].failed} başarısız.{' '}
                  {value.jobs[0].error}
                </p>
              )}
            </Card>
            <Card className="min-w-0 space-y-3 p-5" aria-label="Saklanan fatura kayıtları">
              <h2 className="font-bold">İnceleme dosyaları</h2>
              {!value.dossiers ? (
                <p className="text-sm text-ink-2">
                  Bu taramada hazırlanmış inceleme adayı yok. Eşik altındaki bir kaydı incelemek için canlı
                  sonuçtan seçip incelemeye ekleyebilirsiniz.
                </p>
              ) : records.isPending ? (
                <Skeleton className="h-20" />
              ) : (
                !records.isError &&
                records.data && (
                  <>
                    <p className="text-sm text-ink-2">
                      {n(records.data.total)} dosya · {offset + 1}–{Math.min(offset + 30, records.data.total)}
                    </p>
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[600px] text-left text-sm">
                        <thead>
                          <tr className="border-b border-line">
                            <th className="p-2">İşlem</th>
                            <th className="p-2">Yerel model</th>
                            <th className="p-2">İnsan incelemesi</th>
                          </tr>
                        </thead>
                        <tbody>
                          {records.data.rows.map((r) => (
                            <tr key={r.record_id} className="border-b border-line">
                              <td className="p-2">
                                <button
                                  className="break-all text-left font-semibold underline"
                                  onClick={() => setParams({ tarama: runId!, kayit: r.record_id })}
                                >
                                  {r.record_id}
                                </button>
                              </td>
                              <td className="p-2">{label(r.llm_state)}</td>
                              <td className="p-2">{label(r.human_state)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="flex gap-3">
                      <Button
                        variant="secondary"
                        disabled={!offset}
                        onClick={() => {
                          setOffset(Math.max(0, offset - 30))
                          setParams({ tarama: runId! })
                        }}
                      >
                        Önceki
                      </Button>
                      <Button
                        variant="secondary"
                        disabled={offset + 30 >= records.data.total}
                        onClick={() => {
                          setOffset(offset + 30)
                          setParams({ tarama: runId! })
                        }}
                      >
                        Sonraki
                      </Button>
                    </div>
                  </>
                )
              )}
            </Card>
            {dossier && (
              <SavedDossier
                dossier={dossier}
                busy={!!active || generate.isPending || value.state !== 'completed'}
                generate={() => generate.mutate({ ids: [dossier.packet.record_id] })}
                refresh={refresh}
              />
            )}
          </>
        )}
      </div>
    </Page>
  )
}
