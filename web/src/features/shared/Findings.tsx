import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import {
  Search,
  ExternalLink,
  Copy,
  Sparkles,
  FileText,
  ChevronDown,
  Database,
  ListChecks,
  MessageCircleQuestion,
  Scale,
  ShieldAlert,
  CircleDashed,
  LoaderCircle,
  X,
  ChevronsDownUp,
  ChevronsUpDown,
  Link2,
  FileDown,
} from 'lucide-react'
import { toast } from 'sonner'
import type { AnalysisResult, Argument } from '@/lib/api/types'
import {
  type FindingView,
  type DiffKind,
  latestModelRationale,
  latestRag,
  rationaleText,
  statusLabel,
} from '@/lib/findings'
import { eligibility, findingStatus, legalState, tableLabel, temporal } from '@/lib/labels'
import { Badge, CopyId, EmptyState, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { ContextContent, ContextItem, ContextMenu, ContextTrigger, Segmented, Sheet, Tip } from '@/components/ui/overlay'
import { useHotkeys } from '@/lib/hotkeys'
import { usePrefs } from '@/stores/prefs'
import { copyText } from '@/lib/download'
import { cn } from '@/lib/cn'
import { fmt } from '@/lib/format'
import { findingAsText } from '@/features/export/text'
import { Term } from './Glossary'

export interface RationaleHandlers {
  model?: (f: FindingView, a: Argument) => void
  rag?: (f: FindingView) => void
  ragAll?: (pending: FindingView[]) => void
  batchProgress?: { done: number; total: number; currentId: string } | null
  busyKey?: string | null
  startedAt?: number | null
  cancel?: () => void
  modelAvailable?: boolean
  exportCard?: (f: FindingView) => void
}

function StatusBadges({ f }: { f: FindingView }) {
  const st = findingStatus[f.status]
  const ls = f.legalState ? legalState[f.legalState] : null
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <Badge tone={st?.tone ?? 'neutral'} dot>
        {st?.label ?? f.status}
      </Badge>
      {ls && (
        <Tip content={ls.hint}>
          <Badge tone={ls.tone}>{ls.label}</Badge>
        </Tip>
      )}
    </div>
  )
}

function DiffBadge({ kind }: { kind?: DiffKind }) {
  if (!kind || kind === 'same') return null
  return <Badge tone={kind === 'new' ? 'info' : 'warning'} className="h-5 px-1.5 text-[0.625rem]">{kind === 'new' ? 'Yeni' : 'Değişti'}</Badge>
}

export function LongTaskBar({ startedAt, label, onCancel, budgetSec = 180 }: { startedAt: number; label: string; onCancel?: () => void; budgetSec?: number }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(t)
  }, [])
  const ms = now - startedAt
  const pct = Math.min(100, (ms / 1000 / budgetSec) * 100)
  return (
    <div className="rounded-lg border border-brass/30 bg-brass-soft/60 p-3" role="status" aria-live="polite">
      <div className="flex items-center gap-3">
        <LoaderCircle className="size-4 shrink-0 animate-spin text-brass" />
        <span className="min-w-0 flex-1 text-sm font-semibold text-ink">{label}</span>
        <span className="tnum font-mono text-xs text-muted">
          {fmt.duration(ms)} / {budgetSec} sn
        </span>
        {onCancel && (
          <Button size="sm" variant="ghost" onClick={onCancel} icon={<X />}>
            İptal
          </Button>
        )}
      </div>
      <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3">
        <div className="h-full rounded-full bg-brass transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-2 text-xs text-muted">İlk model yüklemesi birkaç dakika sürebilir. İptal ederseniz sunucu işlemi tamamlar; sonuç bu ekrana alınmaz.</p>
    </div>
  )
}

function ArgumentCard({
  f,
  a,
  result,
  handlers,
}: {
  f: FindingView
  a: Argument
  result: AnalysisResult
  handlers: RationaleHandlers
}) {
  const [open, setOpen] = useState(false)
  const ls = legalState[a.state]
  const tmp = a.applicability ? temporal[a.applicability.temporal_status] : null
  const busy = handlers.busyKey === `model:${f.id}:${a.id}`
  const attempt = latestModelRationale(result, f.section, f.id, a.id)
  const text = attempt?.mode === 'llm_draft' ? rationaleText(attempt, a) : null
  return (
    <article className="rounded-lg border border-line bg-surface">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <p className="font-semibold text-ink">
            {a.law} <span className="text-brass">· m.{a.article}</span>
          </p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {ls && <Badge tone={ls.tone}>{ls.label}</Badge>}
            {tmp && <Badge tone={tmp.tone}>{tmp.label}</Badge>}
            {a.applicability && <Badge>{eligibility[a.applicability.eligibility] ?? a.applicability.eligibility}</Badge>}
          </div>
        </div>
        <div className="flex items-center gap-1">
          {a.url && (
            <Button asChild size="sm" variant="ghost">
              <a href={a.url} target="_blank" rel="noreferrer noopener">
                <ExternalLink /> Resmî metin
              </a>
            </Button>
          )}
        </div>
      </header>
      <dl className="space-y-3 px-4 py-3 text-sm">
        {a.norm_paraphrase && (
          <div>
            <dt className="eyebrow mb-1">Hükmün koşulu</dt>
            <dd className="leading-relaxed text-ink-2">{a.norm_paraphrase}</dd>
          </div>
        )}
        {a.rule_connection && (
          <div>
            <dt className="eyebrow mb-1">Bu bulguyla neden ilgili?</dt>
            <dd className="leading-relaxed text-ink-2">{a.rule_connection}</dd>
          </div>
        )}
        {a.conditional_application && (
          <div>
            <dt className="eyebrow mb-1">Koşullu uygulama ve sınır</dt>
            <dd className="leading-relaxed text-ink-2">{a.conditional_application}</dd>
          </div>
        )}
        {(a.mapping_limit || a.applicability?.reasons?.length || a.source_excerpts?.length) && (
          <div>
            <button className="flex items-center gap-1 text-xs font-semibold text-muted hover:text-ink" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
              <ChevronDown className={cn('size-3.5 transition-transform', open && 'rotate-180')} />
              Eşleme sınırı, tarih doğrulaması ve kaynak alıntıları
            </button>
            {open && (
              <div className="mt-2 space-y-2 rounded-md bg-surface-2/60 p-3 text-xs leading-relaxed text-muted">
                {a.mapping_limit && <p><strong className="text-ink-2">Eşleme sınırı:</strong> {a.mapping_limit}</p>}
                {a.applicability?.reasons?.map((r, i) => <p key={i}>{r}</p>)}
                {a.source_excerpts?.map((x) => (
                  <blockquote key={x.id} className="border-l-2 border-brass/60 pl-3 text-ink-2">
                    {x.text}
                    {x.locator && <span className="text-muted"> — {fmt.sourceLocator(x.locator)}</span>}
                  </blockquote>
                ))}
              </div>
            )}
          </div>
        )}
      </dl>
      {(handlers.model || attempt) && (
        <footer className="border-t border-line px-4 py-3">
          {busy && handlers.startedAt ? (
            <LongTaskBar startedAt={handlers.startedAt} label="Kaynaklı gerekçe taslağı yazılıyor…" onCancel={handlers.cancel} />
          ) : text ? (
            <div className="space-y-2">
              <p className="eyebrow flex items-center gap-1.5 text-brass">
                <Sparkles className="size-3" /> Model gerekçe taslağı
              </p>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink-2">{text}</p>
              <p className="text-[0.6875rem] text-muted">Taslak; hukuk onayı değildir. {attempt?.generated_at && `· ${fmt.dateTime(attempt.generated_at)}`}</p>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-muted">
                {attempt?.mode === 'fallback' ? `Model yanıtı kabul edilmedi (${attempt.failure_code ?? 'hata'}); kaynaklı gerekçe kullanılıyor.` : 'Bu dayanağa özel gerekçe taslağı · yerel model'}
              </p>
              {handlers.model && <Tip content={handlers.modelAvailable === false ? 'Yerel model hazır değil. Yardım → Yerel model.' : undefined}>
                <span>
                  <Button size="sm" icon={<Sparkles />} onClick={() => handlers.model!(f, a)} disabled={!!handlers.busyKey || handlers.modelAvailable === false}>
                    Kaynaklı gerekçe taslağı yaz
                  </Button>
                </span>
              </Tip>}
            </div>
          )}
        </footer>
      )}
    </article>
  )
}

function Section({ icon, title, children, count }: { icon: React.ReactNode; title: string; children: React.ReactNode; count?: number }) {
  return (
    <section>
      <h4 className="mb-3 flex items-center gap-2 text-sm font-bold text-ink [&_svg]:size-4 [&_svg]:text-brass">
        {icon}
        {title}
        {count !== undefined && <span className="tnum text-xs font-semibold text-muted">{count}</span>}
      </h4>
      {children}
    </section>
  )
}

export function FindingDetail({
  f,
  result,
  handlers,
  onEvidence,
}: {
  f: FindingView
  result: AnalysisResult
  handlers: RationaleHandlers
  onEvidence: (id?: string) => void
}) {
  const isUser = usePrefs((s) => s.mode) === 'user'
  const rag = f.section === 'main' ? latestRag(result, f.id) : null
  const ragText = rag && rag.status === 'llm_draft' ? rationaleText(rag) : null
  const ragBusy = handlers.busyKey === `rag:${f.id}`
  return (
    <div className="space-y-7">
      <header>
        <div className="flex flex-wrap items-center gap-2">
          <CopyId value={f.id} />
          {!isUser && <span className="text-xs text-muted">· {f.control}</span>}
        </div>
        <h3 className="mt-2 text-xl font-bold leading-snug text-ink">{f.title}</h3>
        <div className="mt-3">
          <StatusBadges f={f} />
        </div>
        <p className="mt-4 text-[0.9375rem] leading-relaxed text-ink-2">{f.statement ?? f.observation}</p>
        {f.sourceNote && <p className="mt-2 text-xs text-muted">{f.sourceNote}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            size="sm"
            icon={<Copy />}
            onClick={async () => {
              await copyText(findingAsText(f))
              toast.success('Bulgu rapor biçiminde kopyalandı')
            }}
          >
            Rapor biçiminde kopyala
          </Button>
          {handlers.exportCard && (
            <Button size="sm" variant="ghost" icon={<FileDown />} onClick={() => handlers.exportCard!(f)}>
              PDF kartı
            </Button>
          )}
          {f.evidence.length > 0 && (
            <Button size="sm" variant="ghost" icon={<Database />} shortcut="E" onClick={() => onEvidence()}>
              Kanıt kayıtları
            </Button>
          )}
        </div>
      </header>

      {f.facts.length > 0 && (
        <Section icon={<ListChecks />} title="Hesaplanan olgular" count={f.facts.length}>
          <div className="overflow-hidden rounded-lg border border-line">
            <table className="w-full text-sm">
              <tbody className="divide-y divide-line">
                {f.facts.map((x) => (
                  <tr key={x.id} className="align-top">
                    <td className="w-1/2 px-4 py-2.5 text-ink-2">{x.label}</td>
                    <td className="tnum px-4 py-2.5 font-semibold text-ink">{x.value}</td>
                    <td className="px-3 py-2.5 text-right">
                      <div className="flex flex-wrap justify-end gap-1">
                        {x.evidence_ids.slice(0, 4).map((id) => (
                          <button key={id} onClick={() => onEvidence(id)} className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-[0.6875rem] text-muted hover:bg-brass-soft hover:text-brass-strong">
                            {id}
                          </button>
                        ))}
                        {x.evidence_ids.length > 4 && <span className="text-[0.6875rem] text-muted">+{x.evidence_ids.length - 4}</span>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      <Section icon={<Scale />} title="Mevzuat dayanağı" count={f.arguments.length}>
        {f.arguments.length ? (
          <div className="space-y-3">
            {f.arguments.map((a) => (
              <ArgumentCard key={a.id} f={f} a={a} result={result} handlers={handlers} />
            ))}
          </div>
        ) : (
          <Notice tone="neutral" title={f.legalState ? legalState[f.legalState]?.label : 'Mevzuat eşlemesi yapılmadı'}>
            {f.unmappedReason ?? 'Bu bulgu için tarih ve kapsamı doğrulanmış bir hüküm seçilmedi. Sözleşmesel veya veri kaynaklı fark kendiliğinden kanun ihlali değildir.'}
          </Notice>
        )}
      </Section>

      {f.section === 'main' && (handlers.rag || rag) && (
        <Section icon={<Sparkles />} title="Bulgunun yazılı açıklaması · yerel model">
          {ragBusy && handlers.startedAt ? (
            <LongTaskBar startedAt={handlers.startedAt} label="Kaynaklar getiriliyor ve açıklama yazılıyor…" onCancel={handlers.cancel} />
          ) : ragText ? (
            <div className="rounded-lg border border-brass/30 bg-brass-soft/40 p-4">
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink-2">{ragText}</p>
              <p className="mt-2 text-[0.6875rem] text-muted">Model taslağı · {rag?.generated_at ? fmt.dateTime(rag.generated_at) : ''}</p>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed border-line-strong px-4 py-3">
              <p className="text-sm text-muted">
                {rag ? `Son deneme: ${rag.status === 'abstained' ? 'model çekimser kaldı' : rag.status === 'provider_unavailable' ? 'model kullanılamadı' : 'yanıt reddedildi'}.` : 'Yerel model, ilgili mevzuat parçalarını getirip olguya bağlı bir açıklama yazar.'}
              </p>
              {handlers.rag && <Button size="sm" icon={<Sparkles />} onClick={() => handlers.rag!(f)} disabled={!!handlers.busyKey || handlers.modelAvailable === false}>
                Açıklama yaz
              </Button>}
            </div>
          )}
        </Section>
      )}

      {f.questions.length > 0 && (
        <Section icon={<MessageCircleQuestion />} title="İstenecek belgeler ve sorular" count={f.questions.length}>
          <ul className="space-y-2">
            {f.questions.map((q) => (
              <li key={q.id} className="flex gap-3 rounded-md bg-surface-2/60 px-3 py-2 text-sm text-ink-2">
                <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-brass" />
                {q.text}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {f.missing.length > 0 && (
        <Section icon={<CircleDashed />} title="Eksik bilgiler" count={f.missing.length}>
          <ul className="list-disc space-y-1 pl-5 text-sm text-ink-2">
            {f.missing.map((m, i) => <li key={i}>{m}</li>)}
          </ul>
        </Section>
      )}

      {f.counterpoints.length > 0 && (
        <Section icon={<ShieldAlert />} title="Alternatif açıklamalar" count={f.counterpoints.length}>
          <ul className="space-y-2 text-sm text-muted">
            {f.counterpoints.map((c) => (
              <li key={c.id} className="border-l-2 border-line-strong pl-3">{c.text}</li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  )
}

export function EvidenceDrawer({ f, focusId, open, onOpenChange }: { f: FindingView | null; focusId?: string; open: boolean; onOpenChange: (o: boolean) => void }) {
  useEffect(() => {
    if (open && focusId) setTimeout(() => document.getElementById(`ev-${focusId}`)?.scrollIntoView({ block: 'center', behavior: 'smooth' }), 120)
  }, [open, focusId])
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Kanıt kayıtları" description={f ? `${f.id} · ${f.title}` : undefined} width="max-w-2xl">
      <div className="space-y-3">
        {f?.evidence.map((e) => (
          <article key={e.id} id={`ev-${e.id}`} className={cn('rounded-lg border bg-surface', e.id === focusId ? 'border-brass ring-2 ring-brass/20' : 'border-line')}>
            <header className="flex items-center justify-between border-b border-line px-4 py-2.5">
              <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                <Link2 className="size-3.5 text-brass" />
                {tableLabel[e.table] ?? e.table}
                <span className="font-mono text-xs text-muted">{String(e.record.id ?? '')}</span>
              </span>
              <CopyId value={e.id} />
            </header>
            <dl className="grid grid-cols-[minmax(8rem,auto)_1fr] gap-x-4 gap-y-1 px-4 py-3 text-xs">
              {Object.entries(e.record)
                .filter(([, v]) => v !== null && v !== '' && v !== undefined && !(Array.isArray(v) && !v.length))
                .map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="font-mono text-muted">{k}</dt>
                    <dd className="break-all text-ink-2">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</dd>
                  </div>
                ))}
            </dl>
          </article>
        ))}
      </div>
    </Sheet>
  )
}

export function FindingsWorkspace({
  views,
  result,
  handlers,
  diff,
  resolved,
}: {
  views: FindingView[]
  result: AnalysisResult
  handlers: RationaleHandlers
  diff?: Map<string, DiffKind>
  resolved?: FindingView[]
}) {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const filter = (params.get('durum') ?? 'all') as 'all' | 'review_candidate' | 'insufficient_evidence'
  const selectedId = params.get('bulgu')
  const [evidence, setEvidence] = useState<{ open: boolean; focus?: string }>({ open: false })
  const [compact, setCompact] = useState(false)
  const searchRef = useRef<HTMLInputElement>(null)

  const setParam = (k: string, v: string | null) => {
    const p = new URLSearchParams(params)
    if (v === null || v === '' || v === 'all') p.delete(k)
    else p.set(k, v)
    setParams(p, { replace: true })
  }

  const list = useMemo(() => {
    const s = q.trim().toLocaleLowerCase('tr-TR')
    return views.filter(
      (v) =>
        (filter === 'all' || v.status === filter) &&
        (!s || `${v.id} ${v.title} ${v.observation} ${v.control}`.toLocaleLowerCase('tr-TR').includes(s)),
    )
  }, [views, q, filter])
  const current = list.find((v) => v.id === selectedId) ?? list[0] ?? null
  const idx = current ? list.indexOf(current) : -1

  useHotkeys(
    {
      j: () => list[idx + 1] && setParam('bulgu', list[idx + 1].id),
      k: () => idx > 0 && setParam('bulgu', list[idx - 1].id),
      e: () => current?.evidence.length && setEvidence({ open: true }),
      '/': () => searchRef.current?.focus(),
    },
    [list, idx, current],
  )

  const pendingRag = useMemo(
    () =>
      views.filter(
        (v) =>
          v.section === 'main' &&
          v.status === 'review_candidate' &&
          latestRag(result, v.id)?.status !== 'llm_draft',
      ),
    [views, result],
  )

  if (!views.length)
    return (
      <EmptyState
        icon={<ListChecks />}
        title="İnceleme adayı bulunmadı"
        description="Seçili kontrollerde işaret oluşmadı. Bu, hukuki uygunluk kararı değildir; kontroller sekmesinden hangi kayıtların değerlendirildiğini görebilirsiniz."
      />
    )

  const counts = {
    all: views.length,
    review_candidate: views.filter((v) => v.status === 'review_candidate').length,
    insufficient_evidence: views.filter((v) => v.status === 'insufficient_evidence').length,
  }

  return (
    <div className="grid min-h-[34rem] lg:grid-cols-[minmax(19rem,25rem)_1fr]">
      <div className="flex min-h-0 flex-col border-b border-line lg:border-b-0 lg:border-r">
        <div className="space-y-3 border-b border-line p-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <input
              ref={searchRef}
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setParam('q', e.target.value)
              }}
              placeholder="Bulgularda ara…  /"
              className="field h-9 pl-9"
              aria-label="Bulgularda ara"
            />
          </div>
          <div className="flex items-center justify-between gap-2">
            <Segmented
              size="sm"
              label="Durum filtresi"
              value={filter}
              onChange={(v) => setParam('durum', v)}
              options={[
                { value: 'all', label: 'Tümü', count: counts.all },
                { value: 'review_candidate', label: 'Aday', count: counts.review_candidate },
                { value: 'insufficient_evidence', label: 'Eksik kanıt', count: counts.insufficient_evidence },
              ]}
            />
            <Tip content={compact ? 'Ayrıntılı liste' : 'Sıkı liste'}>
              <Button size="icon-sm" variant="ghost" aria-label="Liste yoğunluğu" onClick={() => setCompact((c) => !c)}>
                {compact ? <ChevronsUpDown /> : <ChevronsDownUp />}
              </Button>
            </Tip>
          </div>
          {handlers.ragAll && (handlers.batchProgress || pendingRag.length > 0) && (
            <div className="pt-1">
              {handlers.batchProgress ? (
                <div className="flex items-center justify-between gap-2 rounded-md border border-brass/30 bg-brass-soft/60 px-2.5 py-2 text-xs">
                  <span className="flex items-center gap-2 font-semibold text-ink">
                    <LoaderCircle className="size-3.5 animate-spin text-brass" />
                    Açıklanıyor: {handlers.batchProgress.done} / {handlers.batchProgress.total} ({handlers.batchProgress.currentId})
                  </span>
                  {handlers.cancel && (
                    <Button size="sm" variant="ghost" onClick={handlers.cancel} icon={<X />}>
                      Durdur
                    </Button>
                  )}
                </div>
              ) : (
                <Tip content={handlers.modelAvailable === false ? 'Yerel model hazır değil. Yardım → Yerel model.' : 'Uygun tüm inceleme adayları için sırayla kaynaklı yazılı açıklama üretir.'}>
                  <span className="block">
                    <Button
                      size="sm"
                      variant="secondary"
                      className="w-full"
                      icon={<Sparkles />}
                      onClick={() => handlers.ragAll!(pendingRag)}
                      disabled={!!handlers.busyKey || handlers.modelAvailable === false}
                    >
                      Tüm uygun bulguları açıkla ({pendingRag.length})
                    </Button>
                  </span>
                </Tip>
              )}
            </div>
          )}
        </div>
        <ul className="max-h-[70vh] min-h-0 flex-1 overflow-y-auto p-2" role="listbox" aria-label="Bulgular">
          {list.map((v) => {
            const active = current?.id === v.id
            const st = findingStatus[v.status]
            return (
              <ContextMenu key={v.id}>
                <ContextTrigger asChild>
                  <li>
                    <button
                      role="option"
                      aria-selected={active}
                      onClick={() => setParam('bulgu', v.id)}
                      className={cn(
                        'relative w-full rounded-md px-3 text-left transition-colors',
                        compact ? 'py-2' : 'py-3',
                        active ? 'bg-surface-2' : 'hover:bg-surface-2/60',
                      )}
                    >
                      {active && <span className="absolute inset-y-2 left-0 w-[2px] rounded-full bg-brass" />}
                      <span className="flex items-center gap-2">
                        <span className={cn('size-2 shrink-0 rounded-full', { serious: 'bg-serious', warning: 'bg-warning', good: 'bg-good', neutral: 'bg-muted' }[st?.tone as string] ?? 'bg-muted')} />
                        <span className="font-mono text-[0.6875rem] text-muted">{v.id.length > 18 ? v.id.slice(0, 18) + '…' : v.id}</span>
                        <DiffBadge kind={diff?.get(v.id)} />
                        {v.legalState === 'conditional_concern' && <Scale className="ml-auto size-3.5 text-critical" aria-label="Koşullu aykırılık şüphesi" />}
                      </span>
                      <span className={cn('mt-1 block font-semibold leading-snug text-ink', compact ? 'truncate text-[0.8125rem]' : 'text-sm')}>{v.title}</span>
                      {!compact && <span className="mt-1 line-clamp-2 block text-xs leading-relaxed text-muted">{v.observation}</span>}
                    </button>
                  </li>
                </ContextTrigger>
                <ContextContent>
                  <ContextItem icon={<FileText />} onSelect={() => setParam('bulgu', v.id)}>Aç</ContextItem>
                  <ContextItem icon={<Copy />} onSelect={() => copyText(v.id).then(() => toast('Kimlik kopyalandı'))}>Kimliği kopyala</ContextItem>
                  <ContextItem icon={<Copy />} onSelect={() => copyText(findingAsText(v)).then(() => toast('Rapor biçiminde kopyalandı'))}>Rapor biçiminde kopyala</ContextItem>
                  {handlers.exportCard && <ContextItem icon={<FileDown />} onSelect={() => handlers.exportCard!(v)}>PDF kartı indir</ContextItem>}
                </ContextContent>
              </ContextMenu>
            )
          })}
          {!list.length && <li className="px-3 py-8 text-center text-sm text-muted">Filtreye uygun bulgu yok.</li>}
        </ul>
        {!!resolved?.length && (
          <div className="border-t border-line p-3 text-xs text-muted">
            <p className="font-semibold text-good">Önceki çalıştırmaya göre {resolved.length} bulgu kayboldu:</p>
            <ul className="mt-1 space-y-0.5">
              {resolved.slice(0, 5).map((r) => <li key={r.id} className="truncate line-through">{r.title}</li>)}
            </ul>
          </div>
        )}
        <p className="hidden border-t border-line px-3 py-2 text-[0.6875rem] text-muted lg:block">
          <kbd className="font-mono">J</kbd>/<kbd className="font-mono">K</kbd> gezin · <kbd className="font-mono">E</kbd> kanıt · <Term id="inceleme_adayi">inceleme adayı nedir?</Term>
        </p>
      </div>
      <div className="min-w-0 p-5 sm:p-7">
        {current ? (
          <FindingDetail key={current.id} f={current} result={result} handlers={handlers} onEvidence={(id) => setEvidence({ open: true, focus: id })} />
        ) : (
          <p className="text-sm text-muted">Soldan bir bulgu seçin.</p>
        )}
      </div>
      <EvidenceDrawer f={current} focusId={evidence.focus} open={evidence.open} onOpenChange={(o) => setEvidence({ open: o })} />
    </div>
  )
}

export function ChecksTable({ checks }: { checks: { id: string; title: string; status: string; detail: string; date?: string }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="bg-surface-2/60 text-left text-xs font-semibold text-muted">
          <tr>
            <th className="px-5 py-2.5">Kontrol</th>
            <th className="px-5 py-2.5">Durum</th>
            <th className="px-5 py-2.5">Ayrıntı</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {checks.map((c) => {
            const st = findingStatus[c.status]
            return (
              <tr key={c.id} className="align-top">
                <td className="px-5 py-3">
                  <span className="font-semibold text-ink">{c.title}</span>
                  <span className="mt-0.5 block font-mono text-[0.6875rem] text-muted">{c.date ? `${fmt.date(c.date)} · ` : ''}{c.id}</span>
                </td>
                <td className="px-5 py-3">
                  <Badge tone={st?.tone ?? 'neutral'} dot>{st?.label ?? statusLabel(c.status)}</Badge>
                </td>
                <td className="px-5 py-3 text-ink-2">{c.detail || '—'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
