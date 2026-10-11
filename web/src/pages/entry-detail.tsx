import { ArrowLeft, CircleAlert, Database, Download, Link2, Trash2, UserRoundX } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'

import { ReviewBadge, RiskBadge } from '@/components/badges'
import { ContributionChart } from '@/components/lazy-charts'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section } from '@/components/primitives'
import { LinesTable } from '@/components/tables'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Label } from '@/components/ui/label'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import { clearReview, entryUrl, saveReview, type EntryDetail, type EvidencePacket, type LinkedEntry, type Verdict } from '@/lib/api'
import { formatAmount, formatDate, formatDateTime, formatNumber, formatScore } from '@/lib/format'
import { cn } from '@/lib/utils'
import { entryPath, VERDICTS } from '@/lib/verdicts'

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{name}</dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  )
}

function LinkedCard({ linked, users }: { linked: LinkedEntry; users: string[] }) {
  const linkedUsers = linked.users?.length ? linked.users : linked.user ? [linked.user] : []
  const differentUser = linked.available && linkedUsers.length > 0 && users.length > 0
    && !linkedUsers.some((value) => users.includes(value))
  return (
    <div className="rounded-lg ring-1 ring-foreground/10">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2.5 text-sm">
        <Link2 className="size-4 text-muted-foreground" aria-hidden />
        <span className="text-muted-foreground">{linked.relation === 'target' ? 'Bu fişin bağlandığı fiş' : 'Bu fişe bağlanan fiş'}</span>
        {linked.tier !== null ? (
          <Link to={entryPath(linked.entry_id)} className="font-medium underline-offset-4 hover:underline">
            {linked.entry_id}
          </Link>
        ) : (
          <span className="font-medium">{linked.entry_id}</span>
        )}
        {linked.available && (
          <span className="text-muted-foreground">
            {(linkedUsers.length > 1 ? linkedUsers.join(', ') : linkedUsers[0] ?? 'Kullanıcı bilinmiyor')} · {formatDateTime(linked.entered)} · {formatAmount(linked.gross)}
          </span>
        )}
        {differentUser && (
          <Badge variant="outline" className="gap-1.5">
            <UserRoundX className="size-3.5 text-status-serious" aria-hidden /> Kullanıcı farklı
          </Badge>
        )}
        {linked.tier !== null && <RiskBadge tier={linked.tier} className="ml-auto" />}
      </div>
      {linked.available ? (
        <div className="border-t">
          <LinesTable lines={linked.lines} />
        </div>
      ) : (
        <p className="border-t px-3 py-2.5 text-sm text-muted-foreground">Bu fişin satırları elde yok. Eksik geçmiş bağlantılı riskleri gizleyebilir; tek başına hile kanıtı değildir.</p>
      )}
    </div>
  )
}

function ReviewForm({ detail, reviewer, disabled, onSaved }: { detail: EntryDetail; reviewer: string; disabled: boolean; onSaved: () => void }) {
  const history = useApi<{ items: { action: string; verdict?: Verdict | null; note: string; reviewer: string; updated_at: string }[] }>(
    entryUrl(detail.dataset, detail.entry_id, '/review-history'),
  )
  const [verdict, setVerdict] = useState<Verdict | null>(detail.review)
  const [note, setNote] = useState(detail.review_detail?.note ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError(undefined)
    try {
      await action()
      onSaved()
      history.reload()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Karar kaydedilemedi.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Karar">
        {VERDICTS.map((item) => (
          <Button key={item.key} disabled={disabled || busy} variant={verdict === item.key ? 'default' : 'outline'} aria-pressed={verdict === item.key} onClick={() => setVerdict(item.key)}>
            <item.icon className={cn(verdict !== item.key && item.color)} /> {item.name}
          </Button>
        ))}
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="review-note">Not</Label>
        <Textarea id="review-note" disabled={disabled || busy} value={note} maxLength={2000} rows={3} onChange={(event) => setNote(event.target.value)} placeholder="İncelenen belge, gerekçe, istenen ek bilgi…" />
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button disabled={!verdict || busy || disabled} onClick={() => verdict && run(() => saveReview(detail.dataset, detail.entry_id, { verdict, note, reviewer }))}>
          Kararı kaydet
        </Button>
        {detail.review && (
          <Button variant="ghost" disabled={busy || disabled} onClick={() => run(() => clearReview(detail.dataset, detail.entry_id, reviewer))}>
            <Trash2 /> Kararı kaldır
          </Button>
        )}
        {detail.review_detail && (
          <span className="text-xs text-muted-foreground">
            Son kayıt: {detail.review_detail.reviewer || 'adsız denetçi'} · {formatDateTime(detail.review_detail.updated_at.slice(0, 19))} (UTC)
          </span>
        )}
      </div>
      {!reviewer && <p className="text-xs text-muted-foreground">Kararın kime ait olduğu kaydedilsin diye sağ üstten denetçi adını girebilirsiniz.</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}
      <details className="border-t pt-3 text-sm">
        <summary className="cursor-pointer font-medium">Karar geçmişi</summary>
        {history.loading && !history.data && <p className="mt-2 text-muted-foreground">Geçmiş yükleniyor…</p>}
        {history.error && <p className="mt-2 text-destructive">Karar geçmişi alınamadı: {history.error.message}</p>}
        {history.data && history.data.items.length === 0 && <p className="mt-2 text-muted-foreground">Henüz karar kaydı yok.</p>}
        {history.data && history.data.items.length > 0 && (
          <ol className="mt-2 flex flex-col gap-2">
            {history.data.items.map((item, index) => (
              <li key={`${item.updated_at}-${index}`} className="rounded-md bg-muted/50 p-2">
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-medium">{item.action === 'delete' ? 'Karar silindi' : VERDICTS.find((choice) => choice.key === item.verdict)?.name ?? item.verdict ?? 'Karar güncellendi'}</span>
                  <span className="text-xs text-muted-foreground">{item.reviewer || 'adsız denetçi'} · {formatDateTime(item.updated_at.slice(0, 19))} (UTC)</span>
                </div>
                {item.note && <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{item.note}</p>}
              </li>
            ))}
          </ol>
        )}
      </details>
    </div>
  )
}

export function EntryDetailPage() {
  const { entryId = '' } = useParams()
  const { dataset, reviewer } = useApp()
  const [showProvenance, setShowProvenance] = useState(false)
  const state = useApi<EntryDetail>(entryUrl(dataset, entryId))
  const provenance = useApi<EvidencePacket>(showProvenance ? entryUrl(dataset, entryId, '/evidence') : null)
  return (
    <>
      <Button variant="ghost" size="sm" className="self-start" asChild>
        <Link to="/inceleme">
          <ArrowLeft /> İnceleme kuyruğu
        </Link>
      </Button>
      <Loadable state={state} rows={8}>
        {(detail) => {
          const users = detail.users?.length ? detail.users : detail.user ? [detail.user] : []
          const refs = [...new Set(detail.refs?.length ? detail.refs : detail.ref ? [detail.ref] : [])]
            .filter((reference) => reference && reference !== detail.entry_id)
          return (
          <div className="flex flex-col gap-5">
            <PageHeader title={`Fiş ${detail.entry_id}`} description={detail.text ?? undefined}>
              <RiskBadge tier={detail.tier} />
              <Button variant="outline" size="sm" asChild>
                <a href={entryUrl(dataset, detail.entry_id, '/evidence')}>
                  <Download /> Kanıt paketi
                </a>
              </Button>
              <Button variant="outline" size="sm" onClick={() => setShowProvenance((visible) => !visible)} aria-expanded={showProvenance}>
                <Database /> Kaynak izi
              </Button>
            </PageHeader>
            {!!detail.warnings?.length && (
              <Alert>
                <CircleAlert />
                <AlertTitle>Bu analiz için uyarılar</AlertTitle>
                <AlertDescription>
                  <ul className="list-disc space-y-1 pl-5">
                    {detail.warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}
                  </ul>
                </AlertDescription>
              </Alert>
            )}
            <dl className="grid grid-cols-2 gap-4 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:grid-cols-3 lg:grid-cols-6">
              <Fact name="Skor">
                <span className="tabular">{formatScore(detail.score)}</span>
                <span className="ml-1.5 text-xs font-normal text-muted-foreground">alarm eşiği {formatScore(detail.thresholds.medium)}</span>
              </Fact>
              <Fact name="Alarm kanalı">{detail.detector_label}</Fact>
              <Fact name={users.length > 1 ? 'Fiş satırlarındaki kullanıcılar' : 'Kullanıcı'}>{users.length ? users.join(', ') : '–'}</Fact>
              <Fact name="Giriş zamanı">{formatDateTime(detail.entered)}</Fact>
              <Fact name="Belge tarihi">{formatDate(detail.document_date)}</Fact>
              <Fact name="Borç tutarı">
                <span className="tabular">{formatAmount(detail.gross)}</span>
              </Fact>
            </dl>
            <div className="grid gap-5 xl:grid-cols-[3fr_2fr]">
              <div className="flex min-w-0 flex-col gap-5">
                <Section title="Fiş satırları" description={`${detail.lines.length} satır · bilgi kesim zamanı ${formatDateTime(detail.audit_as_of)}`}>
                  <LinesTable lines={detail.lines} />
                </Section>
                <Section title="Bağlantılı fişler" description="Fiş satırlarındaki tüm referanslar ve bu fişe referans veren kayıtlar. Erişilebilir kayıtlar denetim kesim zamanına kadar görünür.">
                  {detail.linked.length === 0 && refs.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Bu fişin görünen bir bağlantısı yok.</p>
                  ) : (
                    <div className="flex flex-col gap-3">
                      {detail.linked.map((linked) => (
                        <LinkedCard key={`${linked.relation}-${linked.entry_id}`} linked={linked} users={users} />
                      ))}
                      {refs.filter((reference) => !detail.linked.some((linked) => linked.relation === 'target' && linked.entry_id === reference)).map((reference) => (
                        <div key={reference} className="rounded-lg border p-3 text-sm">
                          <Link2 className="mr-2 inline size-4 text-muted-foreground" aria-hidden />
                          {reference} · Bu referans için kesim zamanında kayıt bulunamadı.
                        </div>
                      ))}
                    </div>
                  )}
                </Section>
              </div>
              <div className="flex min-w-0 flex-col gap-5">
                <Section title="Alarmın nedeni" description={detail.explanation.note}>
                  {detail.explanation.kind === 'model' ? (
                    <ContributionChart items={detail.explanation.items} />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Kontrolün baktığı koşul</TableHead>
                          <TableHead className="text-right">Değer</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {detail.explanation.items.map((item) => (
                          <TableRow key={item.feature}>
                            <TableCell>{item.name}</TableCell>
                            <TableCell className="tabular text-right">{formatNumber(item.value)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                  <ul className="mt-4 flex flex-col gap-1.5 border-t pt-3 text-sm">
                    {detail.components.map((component) => (
                      <li key={component.detector} className="flex items-center justify-between gap-3">
                        <span className={cn(component.detector !== detail.detector && 'text-muted-foreground')}>{component.name}</span>
                        <span className="tabular font-medium">{formatScore(component.score)}</span>
                      </li>
                    ))}
                  </ul>
                </Section>
                <Section
                  title="Denetçi kararı"
                  description={
                    <>
                      Mevcut durum: <ReviewBadge verdict={detail.review} />
                    </>
                  }
                >
                  <ReviewForm
                    key={`${detail.dataset}:${detail.entry_id}:${detail.review_detail?.updated_at ?? ''}`}
                    detail={detail}
                    reviewer={reviewer}
                    disabled={state.loading || Boolean(state.error) || detail.dataset !== dataset}
                    onSaved={state.reload}
                  />
                </Section>
              </div>
            </div>
            <Section title="Denetim göstergeleri" description="Modelin girdilerinden seçilmiş, fişi bağlamıyla tarif eden değerler. Çözülemeyen referans eksik geçmişi gösterebilir.">
              <div className="grid gap-x-8 md:grid-cols-2">
                {detail.indicators.map((indicator) => (
                  <div key={indicator.key} className="flex items-center justify-between gap-3 border-b py-2 text-sm">
                    <span>{indicator.name}</span>
                    <span className="tabular font-medium">{formatNumber(indicator.value)}</span>
                  </div>
                ))}
              </div>
            </Section>
            {detail.provenance && (
              <Section title="Analiz kaynağı" description="Bu bulguların hangi yükleme ve model sürümüyle üretildiğini gösterir.">
                <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                  {([
                    ['Şirket', detail.provenance.company_id],
                    ['Geçmiş kapsamı', detail.provenance.history_scope],
                    ['Bilgi kesim zamanı', detail.provenance.audit_as_of ?? detail.audit_as_of],
                    ['Analiz kimliği', detail.provenance.analysis_id],
                    ['Girdi SHA-256', detail.provenance.input_sha256],
                    ['Model SHA-256', detail.provenance.model_sha256],
                    ['Ön işleme sürümü', detail.provenance.preprocessing_version],
                  ] as const).filter(([, value]) => value).map(([label, value]) => (
                    <div key={label} className="min-w-0">
                      <dt className="text-xs text-muted-foreground">{label}</dt>
                      <dd className="break-all font-medium">{value}</dd>
                    </div>
                  ))}
                </dl>
              </Section>
            )}
            {showProvenance && (
              <Section title="Kanıt paketinin kaynak izi" description="Yükleme ve model kimlikleri, kaydedilmiş kanıt paketinden okunur.">
                <Loadable state={provenance} rows={2}>
                  {(packet) => packet.provenance || packet.warnings?.length ? (
                    <div className="flex flex-col gap-4">
                      {packet.provenance && (
                        <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                          {Object.entries(packet.provenance).filter(([, value]) => value !== undefined && value !== null && value !== '').map(([key, value]) => (
                            <div key={key} className="min-w-0 border-b py-2">
                              <dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt>
                              <dd className="break-all font-medium">{String(value)}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {!!packet.warnings?.length && (
                        <div>
                          <h3 className="mb-2 text-sm font-semibold">Analiz uyarıları</h3>
                          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                            {packet.warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>
                  ) : <p className="text-sm text-muted-foreground">Bu kanıt paketi kaynak izi alanlarını içermiyor.</p>}
                </Loadable>
              </Section>
            )}
          </div>
          )
        }}
      </Loadable>
    </>
  )
}
