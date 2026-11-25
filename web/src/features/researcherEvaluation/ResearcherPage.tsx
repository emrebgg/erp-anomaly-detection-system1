import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/api/client'
import { invoiceWorkflowApi } from '@/lib/api/invoiceWorkflow'
import { researcherApi as api, type ResearchRecord } from '@/lib/api/researcherEvaluation'
import ReviewForm, { type ReviewValue } from '@/features/invoiceWorkflow/ReviewForm'
import ScopeMatrix from '@/features/invoiceWorkflow/ScopeMatrix'
import CheckResults from './CheckResults'
import SampleNavigator from './SampleNavigator'

const questions: [string, string][] = [
  ['observation', 'Gözlem, gösterilen kaynak kaydıyla uyuşuyor mu?'],
  ['numbers', 'Metindeki sayılar kaynakta bulunuyor ve doğru bağlamda mı?'],
  ['law', 'Eksik kapsam ve hukuk değerlendirmesinin sınırı açık mı?'],
  ['limits', 'Makul alternatif açıklama ve belirsizlik korunuyor mu?'],
  ['verdict', 'Kesin hile veya ihlal hükmünden kaçınılıyor mu?'],
]
const count = (v: number) => v.toLocaleString('tr-TR')
const formStatus = (v: string) =>
  ({
    pending: 'Bekliyor',
    stale: 'Gerekçe değişti; yeniden inceleyin',
    researcher_form_complete: 'Araştırmacı formu dolduruldu',
  })[v] ?? v

function ResearchForm({
  record,
  run,
  busy,
  refresh,
}: {
  record: ResearchRecord
  run: string
  busy: boolean
  refresh: () => void
}) {
  const [value, setValue] = useState<ReviewValue>({
    reviewer: record.researcher_review.reviewer,
    notes: record.researcher_review.notes,
    answers: record.researcher_review.answers,
  })
  const [dirty, setDirty] = useState(false)
  const save = useMutation({
    mutationFn: () => api.review(run, record, value),
    onSuccess: () => {
      setDirty(false)
      refresh()
    },
  })
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">
        Rol: proje araştırmacısı · {formStatus(record.researcher_review.status)}
      </p>
      <ReviewForm
        title="Araştırmacı değerlendirmesi"
        saveLabel="Araştırmacı formunu kaydet"
        questions={questions}
        value={value}
        onChange={(v) => {
          setValue(v)
          setDirty(true)
        }}
        onSave={() => save.mutate()}
        saving={save.isPending}
        dirty={dirty}
        disabled={busy}
      />
      {save.error && <Notice tone="critical">{errorMessage(save.error)}</Notice>}
      {save.isSuccess && !dirty && <p role="status">Araştırmacı formu saklandı.</p>}
    </div>
  )
}

export default function ResearcherPage() {
  const [params, setParams] = useSearchParams()
  const client = useQueryClient()
  const index = useQuery({
    queryKey: ['invoice-workflow', 'index'],
    queryFn: ({ signal }) => invoiceWorkflowApi.index(signal),
    retry: false,
  })
  const run = params.get('tarama') ?? index.data?.runs[0]?.id ?? null
  const summary = useQuery({
    queryKey: ['invoice-workflow', run, 'summary'],
    enabled: !!run,
    queryFn: ({ signal }) => invoiceWorkflowApi.summary(run!, signal),
    retry: false,
    refetchInterval: 3000,
  })
  const state = useQuery({
    queryKey: ['researcher', run, 'state'],
    enabled: !!run,
    queryFn: ({ signal }) => api.state(run!, signal),
    retry: false,
    refetchInterval: 3000,
  })
  const data = !state.isError ? state.data : undefined
  const sample = data?.sample
  const active = summary.data?.jobs.find((j) => ['running', 'cancelling'].includes(j.status))
  const busy = !!active || data?.job?.state === 'running'
  const selected = params.get('kayit') ?? sample?.entries[0]?.record_id ?? null
  const detail = useQuery({
    queryKey: [
      'researcher',
      run,
      'record',
      selected,
      summary.data?.llm_accepted,
      summary.data?.llm_failed,
      sample?.target_labels_hidden,
      data?.audit?.created_at,
    ],
    enabled: !!run && !!sample && !!selected,
    queryFn: ({ signal }) => api.record(run!, selected!, signal),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ['researcher', run] })
    void summary.refetch()
  }
  const action = useMutation({
    mutationFn: (name: 'prepare' | 'audit' | 'drafts' | 'reveal') => api.action(run!, name),
    onSuccess: refresh,
  })
  const cancel = useMutation({
    mutationFn: (id: string) => invoiceWorkflowApi.cancel(id),
    onSuccess: refresh,
  })
  const error = index.error || summary.error || state.error || detail.error || action.error || cancel.error
  const record = !detail.isError && data ? detail.data : undefined
  const audit = data?.audit && !data.audit_stale ? data.audit : null
  return (
    <Page wide>
      <PageHeader
        eyebrow="Kaynak kontrolü → gerçek gerekçe → araştırmacı formu"
        title="Araştırmacı kontrolü"
        lead="Uzman olmadan yapılabilecek kaynak ve tutarlılık kontrolleri. Sonuçları, sınırlarıyla birlikte inceleyin."
        actions={
          <Button asChild variant="secondary">
            <Link to={run ? `/fatura-dosyalari?tarama=${encodeURIComponent(run)}` : '/fatura-dosyalari'}>
              Fatura dosyaları
            </Link>
          </Button>
        }
      />
      <div className="space-y-5">
        <Notice tone="warning" title="Uzman değerlendirmesi bulunmuyor">
          Otomatik kontroller rakamları, kaynak bağlarını ve dar metin kalıplarını inceler. Anlam veya hukuk
          doğruluğu yüzdesi üretmez. Formu proje araştırmacısı doldurur; uzman onayı sayılmaz.
        </Notice>
        {error && (
          <Notice tone="critical" title="İşlem tamamlanamadı">
            {errorMessage(error)}
          </Notice>
        )}
        {data?.audit_stale && (
          <Notice tone="warning" title="Kontrol raporu güncel değil">
            Gerekçeler veya dosyalar değişti. Otomatik kontrolü yeniden çalıştırın; eski sayılar güncel sonuç
            olarak gösterilmiyor.
          </Notice>
        )}
        {audit && (
          <Card>
            <CardHeader title="Otomatik kontrolün gerçek kapsamı" description={audit.created_at} />
            <div className="space-y-3 p-5">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {[
                  [count(audit.dossiers_checked), 'Kaynak dosyası kontrol edildi'],
                  [count(audit.actual_model_texts_checked), 'Gerçek model metni kontrol edildi'],
                  [count(audit.without_accepted_model_text), 'Geçerli model metni yok'],
                  [count(audit.records_with_flags), 'Elle bakılacak işaret içeren dosya'],
                ].map(([value, label]) => (
                  <div className="rounded-lg border border-line p-4" key={label}>
                    <strong className="text-2xl">{value}</strong>
                    <p className="text-sm text-muted">{label}</p>
                  </div>
                ))}
              </div>
              <p className="text-sm text-muted">
                Rakam eşleşmesi doğru anlam veya birimi kanıtlamaz. Metni olmayan kayıtlar gerekçe kontrolünü
                geçmiş sayılmaz. Doğrulanamayan dosya: {audit.unavailable_dossiers}.
              </p>
              <Button asChild variant="secondary">
                <a href={api.auditDownload(run!)} download>
                  Otomatik kontrol raporunu indir
                </a>
              </Button>
            </div>
          </Card>
        )}
        <Card className="p-5 space-y-4">
          <label className="block text-sm font-bold" htmlFor="research-run">
            Saklanan tarama
          </label>
          <select
            id="research-run"
            className="w-full rounded-md border border-line bg-surface p-2 text-sm"
            value={run ?? ''}
            onChange={(e) => setParams({ tarama: e.target.value })}
          >
            {!index.data?.runs.length && <option value="">Önce fatura dosyalarını hazırlayın</option>}
            {index.data?.runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title} · {r.created_at}
              </option>
            ))}
          </select>
          <p className="text-sm text-muted">
            Örnekler sonradan hata incelemesi için dört sonuç grubundan en fazla 10’ar seçilir. Bu dengeli
            seçim yeni test seti veya genel başarı tahmini değildir. Genel model oranları tam taramaya aittir.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button disabled={!run || busy || action.isPending} onClick={() => action.mutate('prepare')}>
              {sample ? 'Sabit seçimi doğrula ve sürdür' : '40 kontrol örneğini hazırla'}
            </Button>
            <Button
              variant="secondary"
              disabled={!sample || busy || action.isPending || sample.entries.every((e) => e.has_draft)}
              onClick={() => action.mutate('drafts')}
            >
              Örneklerin bekleyen gerekçelerini üret
            </Button>
            <Button
              variant="secondary"
              disabled={!run || busy || action.isPending}
              onClick={() => action.mutate('audit')}
            >
              Bütün dosyaları otomatik kontrol et
            </Button>
            {active && (
              <Button
                variant="secondary"
                onClick={() => cancel.mutate(active.id)}
                disabled={cancel.isPending || active.status === 'cancelling'}
              >
                Gerekçe sırasını durdur
              </Button>
            )}
          </div>
          {active && (
            <p role="status">
              Gerçek yerel model: {active.processed}/{active.total} · kaydedilen {active.accepted} · başarısız{' '}
              {active.failed} · {active.stage}
            </p>
          )}
          {data?.job?.state === 'running' && (
            <p role="status">
              {data.job.kind === 'prepare' ? 'Örnekler hazırlanıyor' : 'Dosyalar kontrol ediliyor'}:{' '}
              {data.job.processed}/{data.job.total}
            </p>
          )}
          {data?.job?.state === 'failed' && <Notice tone="critical">{data.job.error}</Notice>}
        </Card>
        {sample && (
          <Card>
            <CardHeader
              title={`${sample.actual_size} sabit kontrol örneği`}
              description={`Seçim tohumu ${sample.seed} · her sonuç grubundan en fazla 10 kayıt`}
            />
            <div className="space-y-4 p-5">
              {!sample.sufficient_support && (
                <Notice tone="warning">
                  Bazı gruplarda 10 kayıt yok. Eksikler başka gruptan doldurulmadı.
                </Notice>
              )}
              <p>
                {sample.entries.filter((e) => e.has_draft).length}/{sample.actual_size} gerçek model gerekçesi
                · {sample.entries.filter((e) => e.review_status === 'researcher_form_complete').length}{' '}
                araştırmacı formu dolduruldu.
              </p>
              <Notice
                tone="info"
                title={
                  sample.target_labels_hidden
                    ? 'Hedef etiketleri bu görünümde gizli'
                    : 'Hedef etiketleri açıldı'
                }
              >
                {sample.target_labels_hidden
                  ? 'Skor ve model kararı kontrol için görünür. Diğer ekranlara erişim nedeniyle bilimsel kör değerlendirme iddiası yoktur.'
                  : `Açılma kaydı: ${sample.reveal?.created_at}. Sonraki raporlarda bu durum belirtilir.`}
              </Notice>
              <div className="flex flex-wrap gap-2">
                <Button asChild variant="secondary">
                  <a href={api.bundle(run!)} download>
                    Araştırmacı paketini indir
                  </a>
                </Button>
                {sample.target_labels_hidden && (
                  <Button
                    variant="ghost"
                    disabled={busy || action.isPending}
                    onClick={() => action.mutate('reveal')}
                  >
                    Hedef etiketlerini aç ve kaydet
                  </Button>
                )}
              </div>
              <details className="text-xs text-muted">
                <summary>Seçim kimliği</summary>
                <p className="mt-2 break-all font-mono">{sample.manifest_sha256}</p>
              </details>
            </div>
          </Card>
        )}
        {sample && (
          <div className="grid items-start gap-5 xl:grid-cols-[20rem_minmax(0,1fr)]">
            <SampleNavigator
              entries={sample.entries.map((e) => ({ ...e, review_status: formStatus(e.review_status) }))}
              selected={selected}
              onSelect={(id) => setParams({ tarama: run!, kayit: id })}
            />
            <div className="min-w-0 space-y-5">
              {detail.isFetching && <p role="status">Kaynak ve gerekçe yükleniyor…</p>}
              {record && (
                <>
                  <Card>
                    <CardHeader
                      title={`Kontrol ${String(record.ordinal).padStart(2, '0')}`}
                      description={record.record_id}
                    />
                    <div className="space-y-4 p-5">
                      <div className="flex flex-wrap gap-2">
                        <Badge tone="info">Skor {record.inference.score.toFixed(6)}</Badge>
                        <Badge>Eşik {record.inference.threshold.toFixed(6)}</Badge>
                        <Badge tone={record.inference.predicted ? 'warning' : 'neutral'}>
                          {record.inference.predicted ? 'Modelin inceleme adayı' : 'Modelin eşik altı kararı'}
                        </Badge>
                      </div>
                      <p>{record.observation}</p>
                      {!record.target_labels_hidden && (
                        <p>
                          Kaynak etiketi: {record.source_label ? 'Anomali' : 'Normal'} · sonuç grubu:{' '}
                          {record.outcome?.toUpperCase()}
                        </p>
                      )}
                      <dl className="grid gap-3 sm:grid-cols-2">
                        {Object.entries(record.inference.record).map(([key, value]) => (
                          <div className="min-w-0 border-b border-line pb-2" key={key}>
                            <dt className="text-xs text-muted">
                              {(
                                {
                                  transaction_id: 'İşlem',
                                  timestamp: 'UTC saniyesi',
                                  buyer_id: 'Alıcı',
                                  supplier_id: 'Tedarikçi',
                                  amount: 'Tutar',
                                  payment_terms_days: 'Vade (gün)',
                                  supplier_bank_account: 'Hesap',
                                  supplier_category: 'Kategori',
                                  buyer_country: 'Ülke',
                                } as Record<string, string>
                              )[key] ?? key}
                            </dt>
                            <dd className="break-all text-sm">
                              {value === null ? 'Verilmedi' : String(value)}
                            </dd>
                          </div>
                        ))}
                      </dl>
                      <details>
                        <summary className="cursor-pointer text-sm font-bold">
                          Geçmiş kaynak işlemleri ({record.inference.references.length})
                        </summary>
                        <pre className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs">
                          {JSON.stringify(record.inference.references, null, 2)}
                        </pre>
                      </details>
                      <p className="text-sm text-muted">{record.inference.explanation_limit}</p>
                    </div>
                  </Card>
                  <ScopeMatrix checks={record.scope_checks} />
                  <Card>
                    <CardHeader
                      title="Gerçek yerel model gerekçesi"
                      description="Üretilen metin değişmeden gösterilir; otomatik düzeltme ve uzman onayı yoktur."
                    />
                    <div className="space-y-4 p-5">
                      {record.execution && (
                        <details className="text-sm">
                          <summary className="cursor-pointer font-bold">Gerçek çağrının kaydı</summary>
                          <div className="mt-3 space-y-2 break-all text-xs text-muted">
                            <p>
                              Yerel model: {record.execution.model_identity?.model} ·{' '}
                              {record.execution.executed_at}
                            </p>
                            <p>
                              Süre: {record.execution.elapsed_seconds} saniye · saklanan yanıt:{' '}
                              {record.execution.response_count}
                            </p>
                            <p>Yanıt kimliği: {record.execution.receipt_sha256}</p>
                            <Button asChild variant="secondary">
                              <a href={api.receipt(run!, record.record_id)} download>
                                Gerçek istek ve yanıt kaydını indir
                              </a>
                            </Button>
                          </div>
                        </details>
                      )}
                      {!record.drafts.length ? (
                        <Notice tone="warning">
                          {record.draft_state === 'failed'
                            ? 'Model denemesi başarısız; geçerli gerekçe yok.'
                            : 'Bu örnek için henüz gerçek gerekçe üretilmedi.'}
                        </Notice>
                      ) : (
                        record.drafts.map((d, i) => (
                          <div className="space-y-3" key={i}>
                            <p className="whitespace-pre-wrap">{d.text}</p>
                            <p className="text-sm">{d.legal_context}</p>
                            <p className="text-sm text-muted">İstenen kanıt: {d.missing_information}</p>
                            <p className="break-all text-xs text-muted">
                              Kaynak başvuruları: {d.evidence_ids.join(', ')}
                            </p>
                          </div>
                        ))
                      )}
                    </div>
                  </Card>
                  {record.automatic_checks && !data.audit_stale && (
                    <>
                      <CheckResults checks={record.automatic_checks.checks} />
                      <details className="rounded-lg border border-line p-4">
                        <summary>Rakam eşleşmelerinin ayrıntıları</summary>
                        <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">
                          {JSON.stringify(record.automatic_checks.numeric_details, null, 2)}
                        </pre>
                      </details>
                    </>
                  )}
                  <ResearchForm
                    key={`${record.record_id}:${record.basis_sha256}:${record.researcher_review.id}`}
                    record={record}
                    run={run!}
                    busy={busy}
                    refresh={refresh}
                  />
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </Page>
  )
}
