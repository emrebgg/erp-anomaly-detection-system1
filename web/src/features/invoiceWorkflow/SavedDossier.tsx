import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { invoiceWorkflowApi as api, type Dossier } from '@/lib/api/invoiceWorkflow'
import { errorMessage } from '@/lib/api/client'
import ScopeMatrix from './ScopeMatrix'
import ReviewForm, { type ReviewValue } from './ReviewForm'

function SavedReview({
  dossier,
  refresh,
  disabled,
}: {
  dossier: Dossier
  refresh: () => void
  disabled: boolean
}) {
  const [value, setValue] = useState<ReviewValue>(() => ({
    reviewer: dossier.review.reviewer,
    notes: dossier.review.notes,
    answers: dossier.review.answers,
  }))
  const [dirty, setDirty] = useState(false)
  const save = useMutation({
    mutationFn: () =>
      api.review(dossier.packet.run_id, {
        record_id: dossier.packet.record_id,
        expected_revision: dossier.revision,
        expected_basis_sha256: dossier.review.reviewed_explanation_sha256,
        ...value,
      }),
    onSuccess: () => {
      setDirty(false)
      refresh()
    },
  })
  return (
    <div className="space-y-3">
      <ReviewForm
        value={value}
        onChange={(v) => {
          setValue(v)
          setDirty(true)
        }}
        onSave={() => save.mutate()}
        saving={save.isPending}
        dirty={dirty}
        disabled={disabled}
      />
      {save.isSuccess && !dirty && (
        <p role="status" className="text-sm text-good">
          İnsan incelemesi bu bilgisayarda saklandı.
        </p>
      )}
      {save.error && (
        <Notice tone="critical" title="İnceleme saklanamadı">
          {errorMessage(save.error)}
        </Notice>
      )}
    </div>
  )
}

export default function SavedDossier({
  dossier,
  busy,
  generate,
  refresh,
}: {
  dossier: Dossier
  busy: boolean
  generate: () => void
  refresh: () => void
}) {
  const packet = dossier.packet
  const latest = dossier.attempts.at(-1)
  return (
    <article className="space-y-5" aria-label="Saklanan fatura incelemesi">
      <Card className="space-y-4 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs text-ink-2">Dosya sürümü {dossier.revision}</p>
            <h2 className="break-all font-bold">{packet.record_id}</h2>
          </div>
          <div className="flex flex-wrap gap-3">
            <a
              className="self-center text-sm underline"
              href={api.report(packet.run_id, packet.record_id)}
              target="_blank"
              rel="noreferrer"
            >
              Yazdırılabilir raporu aç
            </a>
            <Button asChild variant="secondary">
              <a
                href={api.recordDownload(packet.run_id, packet.record_id)}
                download="fatura-inceleme-kaniti.json"
              >
                Seçili dosyayı indir
              </a>
            </Button>
          </div>
        </div>
        <p className="text-sm">{packet.observation}</p>
        <p className="text-sm text-ink-2">{packet.follow_up}</p>
        <dl className="grid gap-3 sm:grid-cols-2">
          {packet.inference.context.map((c) => (
            <div key={c.label} className="border-b border-line pb-2">
              <dt className="text-xs text-ink-2">{c.label}</dt>
              <dd className="font-semibold">{String(c.value)}</dd>
            </div>
          ))}
        </dl>
        <div className="grid gap-3 sm:grid-cols-2">
          {packet.observations.map((o) => (
            <p className="text-sm" key={o.id}>
              {o.label}: <strong>{o.value}</strong> ·{' '}
              {o.state === 'observed'
                ? 'Kaynakta gözlendi; tek başına ihlal değildir'
                : 'Bu gözlemde işaret yok'}
            </p>
          ))}
        </div>
        <details>
          <summary className="cursor-pointer text-sm font-semibold">
            Kaynak kaydı, önceki işlemler ve 74 girdiyi göster
          </summary>
          <pre className="mt-2 max-h-96 overflow-auto rounded-md bg-surface-2 p-3 text-xs">
            {JSON.stringify(packet.inference, null, 2)}
          </pre>
        </details>
        <Notice tone="info" title="Mevzuat eşleştirmesi yapılmadı">
          {packet.rag.reason}
        </Notice>
      </Card>
      <ScopeMatrix checks={packet.scope_checks} />
      <Card className="space-y-4 p-5" aria-label="Saklanan yerel model gerekçesi">
        <h2 className="font-bold">Seçili kaydın yazılı gerekçesi</h2>
        {!latest ? (
          <p className="text-sm text-ink-2">Bu kayıt için yerel model henüz çağrılmadı.</p>
        ) : (
          <>
            <p className="text-xs text-ink-2">
              {latest.state === 'accepted' ? 'Yanıt kaydedildi' : 'Başarısız yanıt'} · {latest.request.model}{' '}
              · {latest.executed_at}
            </p>
            {latest.state === 'accepted' ? (
              latest.draft?.map((d, i) => (
                <div key={i} className="min-w-0 space-y-3 break-words border-l-2 border-brass pl-4">
                  <p className="text-sm">{d.text}</p>
                  <p className="text-sm text-ink-2">{d.legal_context}</p>
                  <p className="text-sm">{d.missing_information}</p>
                  <p className="break-all text-xs text-ink-2">
                    Kaynak kayıt kimlikleri: {d.evidence_ids.join(', ')}
                  </p>
                </div>
              ))
            ) : (
              <Notice tone="warning" title="Geçerli açıklama oluşmadı">
                Yanıt başarısız veya doğrulama kapısından geçmedi. Kod: {latest.failure_code ?? 'bilinmiyor'}.
              </Notice>
            )}
            <details>
              <summary className="cursor-pointer text-xs font-semibold">
                Gerçek model istek ve yanıtını göster
              </summary>
              <pre className="mt-2 max-h-96 overflow-auto bg-surface-2 p-3 text-xs">
                {JSON.stringify(dossier.attempts, null, 2)}
              </pre>
            </details>
          </>
        )}
        <Button
          className="h-auto max-w-full whitespace-normal"
          disabled={busy || latest?.state === 'accepted' || dossier.attempts.length >= 3}
          onClick={generate}
        >
          Bu işlem için yerel modelle gerekçe yaz
        </Button>
        <p className="text-xs text-ink-2">
          Kaynak kimlikleri denetlenir; metnin anlam/hukuk doğruluğu otomatik onaylanmaz. Yeni model
          denemesinde insan formu yeni yanıtı bekler; önceki form geçmişte korunur.
        </p>
      </Card>
      <SavedReview
        key={packet.packet_sha256 + dossier.review.reviewed_explanation_sha256}
        dossier={dossier}
        refresh={refresh}
        disabled={busy}
      />
      <Card className="p-5">
        <details>
          <summary className="cursor-pointer text-sm font-semibold">
            Dosya işlem geçmişi ve kanıt kimliği
          </summary>
          <pre className="mt-2 max-h-80 overflow-auto text-xs">
            {JSON.stringify({ packet_sha256: packet.packet_sha256, history: dossier.history }, null, 2)}
          </pre>
        </details>
      </Card>
    </article>
  )
}
