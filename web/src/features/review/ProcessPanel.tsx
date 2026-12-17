import { useMemo, useState } from 'react'
import { toast } from 'sonner'
import { Workflow, History, Play, Sparkles, FileUp, X } from 'lucide-react'
import type { AnalysisResult, ProcessFinding, ProcessTrace, TextItem } from '@/lib/api/types'
import { endpoints } from '@/lib/api/endpoints'
import { ApiError, errorMessage } from '@/lib/api/client'
import { useWorkspace } from '@/stores/workspace'
import { Badge, Card, CardHeader, EmptyState, Field, Input, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Switch, Tip } from '@/components/ui/overlay'
import { findingStatus, learningStatus, processActivity } from '@/lib/labels'
import { latestRag, rationaleText } from '@/lib/findings'
import { PROSE_WARNING_TEXT, proseWarnings } from '@/lib/proseWarnings'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { LongTaskBar } from '@/features/shared/Findings'
import { Term } from '@/features/shared/Glossary'

const ACT_COLOR: Record<string, string> = {
  order: 'bg-info',
  approval: 'bg-ink-2',
  market_research: 'bg-ink-2',
  invoice: 'bg-brass',
  acceptance: 'bg-good',
  settlement: 'bg-serious',
  advance: 'bg-warning',
  payment: 'bg-serious',
  return: 'bg-critical',
}

type ProcessSource = {
  source_id: string
  law: string
  article: string
  url?: string
  version_id: string
  excerpts?: TextItem[]
}

function Swimlane({ p, flagged }: { p: ProcessTrace; flagged: boolean }) {
  const start = Date.parse(p.start)
  const days = (Date.parse(p.end) - start) / 86400000
  const span = Math.max(1, days)
  const acts = [...new Set(p.events.map((e) => e.activity))]
  return (
    <div className={cn('rounded-lg border p-4', flagged ? 'border-serious/40 bg-serious-soft/30' : 'border-line')}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="font-mono text-xs font-semibold text-ink">{p.order_id}</p>
        <span className="text-xs text-muted">
          {fmt.date(p.start)} → {fmt.date(p.end)} · {days} gün · {p.events.length} olay
        </span>
      </div>
      <div className="space-y-1.5">
        {acts.map((a) => (
          <div key={a} className="grid grid-cols-[6.5rem_1fr] items-center gap-3">
            <span className="truncate text-[0.6875rem] font-semibold text-muted">{processActivity[a] ?? a}</span>
            <div className="relative h-4 rounded-sm bg-surface-2">
              {p.events
                .filter((e) => e.activity === a)
                .map((e) => {
                  const x = ((Date.parse(e.date) - start) / 86400000 / span) * 100
                  return (
                    <Tip key={e.id} content={`${processActivity[a] ?? a} · ${fmt.date(e.date)} · ${e.record_id}`}>
                      <span
                        className={cn('absolute top-0.5 size-3 -translate-x-1/2 rounded-full ring-2 ring-surface', ACT_COLOR[a] ?? 'bg-muted')}
                        style={{ left: `${Math.min(100, Math.max(0, x))}%` }}
                      />
                    </Tip>
                  )
                })}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function ProcessPanel({ result, readOnly = false }: { result: AnalysisResult; readOnly?: boolean }) {
  const st = useWorkspace((s) => s.modules.procurement)
  const patch = useWorkspace((s) => s.patch)
  const [busy, setBusy] = useState<{ key: string; at: number; ctrl: AbortController } | null>(null)
  const pr = result.process_review
  const opts = st.process

  const setOpt = (p: Partial<typeof opts>) => patch('procurement', { process: { ...opts, ...p } })

  const run = async () => {
    const ctrl = new AbortController()
    setBusy({ key: 'process', at: Date.now(), ctrl })
    try {
      const r = await endpoints.processReview(
        {
          session_id: result.review_session_id,
          expected_analysis_sha256: result.analysis_sha256,
          expected_process_sha256: pr?.review_sha256 ?? null,
          reference: opts.reference,
          calibration_start: opts.reference ? opts.calibration_start : null,
          order_before_invoice: opts.order_before_invoice,
          acceptance_before_settlement: opts.acceptance_before_settlement,
          invoice_before_settlement: opts.invoice_before_settlement,
        },
        { signal: ctrl.signal },
      )
      if (useWorkspace.getState().modules.procurement.result !== result) return
      patch('procurement', { result: r, savedCaseId: null })
      toast.success('Süreç incelemesi tamamlandı', { description: `${r.process_review?.findings.length ?? 0} süreç bulgusu` })
    } catch (e) {
      if (useWorkspace.getState().modules.procurement.result !== result) return
      if (!(e instanceof ApiError && e.kind === 'aborted')) toast.error('Süreç incelemesi çalışmadı', { description: errorMessage(e) })
    } finally {
      setBusy(null)
    }
  }

  const useExampleHistory = async () => {
    try {
      const ex = await endpoints.processExample()
      patch('procurement', { process: { ...opts, ...ex.options, referenceName: 'Sentetik geçmiş örneği' } })
      toast.success('Örnek geçmiş seçildi', { description: 'Şimdi “Süreci incele” ile çalıştırın.' })
    } catch (e) {
      toast.error('Örnek geçmiş alınamadı', { description: errorMessage(e) })
    }
  }

  const loadHistory = async (f: File) => {
    try {
      const prev = await endpoints.importPreview(f)
      patch('procurement', { process: { ...opts, reference: prev.input, referenceName: f.name, calibration_start: opts.calibration_start } })
      toast.success('Geçmiş dosyası okundu', { description: `${f.name} · ${Object.values(prev.counts ?? {}).reduce((a, b) => a + b, 0)} kayıt` })
    } catch (e) {
      toast.error('Geçmiş dosyası okunamadı', { description: errorMessage(e) })
    }
  }

  const rag = async (f: ProcessFinding) => {
    if (!pr) return
    const ctrl = new AbortController()
    setBusy({ key: `prag:${f.id}`, at: Date.now(), ctrl })
    try {
      const r = await endpoints.processRagRationale(
        {
          session_id: result.review_session_id,
          expected_analysis_sha256: result.analysis_sha256,
          expected_process_sha256: pr.review_sha256,
          expected_process_rag_sha256: result.process_rag_rationales?.bundle_sha256 ?? null,
          finding_id: f.id,
          profile: 'standard',
        },
        { signal: ctrl.signal },
      )
      if (useWorkspace.getState().modules.procurement.result !== result) return
      patch('procurement', { result: r, savedCaseId: null })
    } catch (e) {
      if (useWorkspace.getState().modules.procurement.result !== result) return
      if (!(e instanceof ApiError && e.kind === 'aborted')) toast.error('Açıklama yazılamadı', { description: errorMessage(e) })
    } finally {
      setBusy(null)
    }
  }

  const flaggedProcesses = useMemo(() => new Set(pr?.findings.filter((f) => f.status === 'review_candidate').map((f) => f.process_id)), [pr])
  const processesById = useMemo(() => new Map(pr?.processes.map((process) => [process.id, process])), [pr])

  return (
    <Card id="surec">
      <CardHeader
        eyebrow="Süreç ve ML incelemesi"
        title="Sıra, bekleme ve geçmişe göre sapma"
        description="Bağlı sipariş, onay, fatura, kabul ve ödeme olayları gün bazında sıralanır. Aynı gün içindeki sıra bilinmez."
        actions={!readOnly &&
          <Button variant="primary" size="sm" icon={<Play />} onClick={run} loading={busy?.key === 'process'} disabled={!!busy}>
            {pr ? 'Süreci yeniden incele' : 'Süreci incele'}
          </Button>
        }
      />
      {!readOnly && <div className="grid gap-6 border-b border-line px-5 py-5 lg:grid-cols-2">
        <div className="space-y-1">
          <p className="eyebrow mb-2">Kurumun beyan ettiği iş akışı</p>
          <Switch checked={opts.order_before_invoice} onChange={(v) => setOpt({ order_before_invoice: v })} label="Sipariş → Fatura" description="Fatura, siparişten önce kaydedilmemeli." />
          <Switch checked={opts.acceptance_before_settlement} onChange={(v) => setOpt({ acceptance_before_settlement: v })} label="Kabul → Kesin ödeme" />
          <Switch checked={opts.invoice_before_settlement} onChange={(v) => setOpt({ invoice_before_settlement: v })} label="Fatura → Kesin ödeme" />
          <p className="pt-2 text-xs text-muted">Bu kutular kurumun beklediği sırayı gösterir; hukuki kural değildir.</p>
        </div>
        <div className="space-y-3">
          <p className="eyebrow">Geçmiş verisiyle öğrenme (isteğe bağlı)</p>
          {opts.reference ? (
            <div className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface-2/60 px-3 py-2 text-sm">
              <span className="flex min-w-0 items-center gap-2">
                <History className="size-4 shrink-0 text-brass" />
                <span className="truncate font-semibold">{opts.referenceName ?? 'Geçmiş dosyası'}</span>
              </span>
              <Button size="icon-sm" variant="ghost" aria-label="Geçmiş dosyasını kaldır" onClick={() => setOpt({ reference: null, referenceName: null, calibration_start: null })}>
                <X />
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <label className="inline-flex">
                <input type="file" accept=".json,.xlsx" className="sr-only" onChange={(e) => e.target.files?.[0] && loadHistory(e.target.files[0])} />
                <span className="inline-flex h-8 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-3 text-[0.8125rem] font-semibold hover:bg-surface-2">
                  <FileUp className="size-4" /> Geçmiş dosyası seç
                </span>
              </label>
              <Button size="sm" variant="ghost" onClick={useExampleHistory}>
                Bu örneğin geçmişini kullan
              </Button>
            </div>
          )}
          <Field label={<Term id="kalibrasyon">Kalibrasyon başlangıcı</Term>} htmlFor="calib" hint="Aynı alıcı, yöntem ve para biriminde en az 20 öğrenme ve 10 kalibrasyon süreci gerekir.">
            <Input id="calib" type="date" value={opts.calibration_start ?? ''} disabled={!opts.reference} onChange={(e) => setOpt({ calibration_start: e.target.value || null })} />
          </Field>
        </div>
      </div>}

      {busy?.key === 'process' && (
        <div className="px-5 py-4">
          <LongTaskBar startedAt={busy.at} label="Süreçler çıkarılıyor ve model değerlendiriliyor…" onCancel={() => busy.ctrl.abort()} budgetSec={120} />
        </div>
      )}

      {!pr ? (
        <EmptyState icon={<Workflow />} title="Süreç incelemesi henüz çalışmadı" description="İş akışı beklentilerini seçip “Süreci incele” ile başlatın. Geçmiş dosyası olmadan yalnız kural incelemesi yapılır." />
      ) : (
        <div className="space-y-6 px-5 py-5">
          <div className="flex flex-wrap gap-2">
            <Badge tone="brass">{pr.processes.length} süreç</Badge>
            <Badge tone={pr.findings.length ? 'serious' : 'good'}>{pr.findings.length} süreç bulgusu</Badge>
            <Badge>{learningStatus[pr.learning.status] ?? pr.learning.status}</Badge>
            {pr.unlinked_record_ids.length > 0 && <Badge tone="warning">{pr.unlinked_record_ids.length} bağlantısız kayıt</Badge>}
          </div>
          {pr.learning.status === 'evaluated' && (
            <Notice tone="info">Model skoru olasılık değildir; geçmiş bekleme eşiği hukuki süre değildir.</Notice>
          )}
          <div className="grid gap-3 xl:grid-cols-2">
            {pr.processes.slice(0, 12).map((p) => (
              <Swimlane key={p.id} p={p} flagged={flaggedProcesses.has(p.id)} />
            ))}
          </div>
          {pr.processes.length > 12 && <p className="text-xs text-muted">İlk 12 süreç gösteriliyor ({pr.processes.length} toplam).</p>}
          {pr.findings.length > 0 && (
            <div>
              <h4 className="mb-3 text-sm font-bold text-ink">Süreç bulguları</h4>
              <ul className="divide-y divide-line rounded-lg border border-line">
                {pr.findings.map((f) => {
                  const s = findingStatus[f.status]
                  const r = latestRag(result, f.id, true)
                  const txt = r?.status === 'llm_draft' ? rationaleText(r) : null
                  const warnings = proseWarnings(txt)
                  const eventIds = new Set(f.event_ids)
                  const events = processesById.get(f.process_id)?.events.filter((event) => eventIds.has(event.id)) ?? []
                  const cited = new Set((r?.output?.connections ?? []).flatMap((connection: { source_ids?: string[] }) => connection.source_ids ?? []))
                  const sources = (r?.packet?.sources as ProcessSource[] | undefined)?.filter((source) => cited.has(source.source_id)) ?? []
                  const questions = (r?.packet?.questions as TextItem[] | undefined)?.filter((question) => r?.output?.question_ids?.includes(question.id)) ?? []
                  return (
                    <li key={f.id} className="px-4 py-3">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-semibold text-ink">{f.title}</p>
                          <p className="mt-0.5 break-words font-mono text-[0.6875rem] text-muted">
                            {f.process_id} · {f.origin === 'workflow_rule' ? 'iş akışı kuralı' : 'model/bekleme'}
                            {f.reason ? ` · ${f.reason}` : ''}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone={s?.tone ?? 'neutral'} dot>{s?.label ?? f.status}</Badge>
                          {!readOnly && <Button size="sm" variant="ghost" icon={<Sparkles />} onClick={() => rag(f)} disabled={!!busy}>
                            LLM açıklaması
                          </Button>}
                        </div>
                      </div>
                      {busy?.key === `prag:${f.id}` && <div className="mt-3"><LongTaskBar startedAt={busy.at} label="Süreç bulgusu açıklanıyor…" onCancel={() => busy.ctrl.abort()} /></div>}
                      {txt && <p className="mt-3 whitespace-pre-wrap rounded-md bg-brass-soft/40 p-3 text-sm text-ink-2 [overflow-wrap:anywhere]">{txt}</p>}
                      {warnings.length > 0 && (
                        <Notice tone="warning" title="Ek metin denetimi uyarısı" className="mt-2">
                          <ul className="list-disc space-y-1 pl-4">
                            {warnings.map((w, i) => (
                              <li key={i}>
                                {PROSE_WARNING_TEXT[w.code]} <span className="text-muted">“{w.excerpt}”</span>
                              </li>
                            ))}
                          </ul>
                        </Notice>
                      )}
                      {txt && r?.packet?.reasoning_mode === 'evidence_only' && <p className="mt-2 text-xs text-muted">Yalnız süreç olguları açıklanır; hukuki dayanak eşleştirilmedi.</p>}
                      {r && !txt && <p className="mt-2 text-xs text-muted">Son deneme: {r.status === 'abstained' ? 'hukuki dayanak tamamlanmadı; olgusal açıklama' : r.status}</p>}
                      {!!events.length && (
                        <details className="mt-3 rounded-md border border-line p-3 text-xs">
                          <summary className="cursor-pointer font-semibold text-ink">Dayanak olaylar · {events.length}</summary>
                          <ul className="mt-2 space-y-2">
                            {events.map((event) => (
                              <li key={event.id} className="break-words text-ink-2">
                                <time dateTime={event.date}>{fmt.date(event.date)}</time> · {processActivity[event.activity] ?? event.activity}
                                <span className="block break-all font-mono text-muted">{event.table} / {event.record_id} · {event.id}</span>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                      {!!sources.length && (
                        <details className="mt-2 rounded-md border border-brass/30 p-3 text-xs">
                          <summary className="cursor-pointer font-semibold text-ink">Gerekçede kullanılan mevzuat · {sources.length}</summary>
                          {sources.map((source) => (
                            <div key={source.source_id} className="mt-3 space-y-2 border-t border-line pt-2">
                              <p className="font-semibold text-ink">{source.law} · {source.article}</p>
                              <p className="break-all font-mono text-muted">{source.version_id}</p>
                              {source.excerpts?.map((excerpt) => (
                                <blockquote key={excerpt.id} className="border-l-2 border-brass pl-2 leading-relaxed text-ink-2">{excerpt.text}</blockquote>
                              ))}
                              {source.url?.startsWith('https://') && (
                                <a className="text-brass underline underline-offset-2" href={source.url} target="_blank" rel="noreferrer">Resmî metni aç</a>
                              )}
                            </div>
                          ))}
                        </details>
                      )}
                      {!!questions.length && (
                        <ul aria-label="İncelenecek belgeler ve sorular" className="mt-3 list-disc space-y-1 pl-4 text-xs text-muted">
                          {questions.map((question) => <li key={question.id}>{question.text}</li>)}
                        </ul>
                      )}
                    </li>
                  )
                })}
              </ul>
            </div>
          )}
        </div>
      )}
    </Card>
  )
}
