import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import {
  Printer,
  FileDown,
  RotateCw,
  ClipboardCheck,
  Trash2,
  Pin,
  PinOff,
  FileText,
  FileSpreadsheet,
  Mail,
  ChevronDown,
  History,
  Check,
  LoaderCircle,
  MessageSquareText,
  FileSearch,
  CircleAlert,
  Users,
  Pencil,
  Inbox,
  PlayCircle,
  Archive,
} from 'lucide-react'
import { useCase } from '@/lib/queries'
import type { CaseFull, CaseStatus } from '@/lib/api/types'
import { caseStatus, caseStatusOrder, caseStatusTone } from '@/lib/labels'
import { checkViews, findingViews, summary } from '@/lib/findings'
import { MODULES, moduleOfResult } from '@/lib/modules'
import { MODULE_ICON } from '@/lib/nav'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { updateCase, deleteWithUndo, caseTarget } from '@/lib/caseOps'
import { endpoints } from '@/lib/api/endpoints'
import { ApiError } from '@/lib/api/client'
import { usePrefs } from '@/stores/prefs'
import { useActions } from '@/stores/actions'
import { announceLeft, announceViewing, onViewersChange, otherViewers } from '@/lib/sync'
import { useHotkeys } from '@/lib/hotkeys'
import { makePacket, packetJson } from '@/lib/reviewPacket'
import { saveText } from '@/lib/download'
import { quickExport } from '@/features/export/engine'
import { Page } from '@/components/shell/PageSkeleton'
import { PageSkeleton } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, Disclaimer, EmptyState, Notice, Stat, Textarea } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Dialog, Menu, MenuContent, MenuItem, MenuLabel, MenuSep, MenuTrigger, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/overlay'
import { ChecksTable, FindingsWorkspace } from '@/features/shared/Findings'
import { ProcessPanel } from '@/features/review/ProcessPanel'

type SaveState = 'idle' | 'dirty' | 'saving' | 'saved' | 'error'

function useViewers(id: string) {
  const [n, setN] = useState(0)
  useEffect(() => {
    announceViewing(id)
    const t = setInterval(() => {
      announceViewing(id)
      setN(otherViewers(id))
    }, 5000)
    const off = onViewersChange(() => setN(otherViewers(id)))
    return () => {
      clearInterval(t)
      off()
      announceLeft(id)
    }
  }, [id])
  return n
}

function NotesEditor({ c }: { c: CaseFull }) {
  const [text, setText] = useState(c.notes)
  const [state, setState] = useState<SaveState>('idle')
  const [savedAt, setSavedAt] = useState<string | null>(null)
  const [conflict, setConflict] = useState<{ mine: string; theirs: CaseFull } | null>(null)
  const [saveRound, setSaveRound] = useState(0)
  const pending = useRef(false)
  const editVersion = useRef(0)
  const draft = useRef(c.notes)
  const snippets = usePrefs((s) => s.noteSnippets)
  const ref = useRef<HTMLTextAreaElement>(null)
  const latest = useRef(c)
  latest.current = c

  useEffect(() => {
    if (state === 'idle' || state === 'saved') {
      draft.current = c.notes
      setText(c.notes)
    }
  }, [c.notes])

  const save = async (value = draft.current) => {
    if (pending.current) return
    if (value === latest.current.notes) return setState('saved')
    const version = editVersion.current
    pending.current = true
    setState('saving')
    try {
      latest.current = await updateCase(latest.current, { notes: value })
      setState(editVersion.current === version ? 'saved' : 'dirty')
      setSavedAt(new Date().toISOString())
    } catch (e) {
      setState('error')
      if (e instanceof ApiError && e.kind === 'conflict') {
        try {
          const theirs = await endpoints.cases.get(latest.current.id)
          setConflict({ mine: draft.current, theirs })
        } catch {
          /* Keep the local draft and visible save error. */
        }
      }
    } finally {
      pending.current = false
      setSaveRound((n) => n + 1)
    }
  }
  useEffect(() => {
    if (state !== 'dirty' || conflict) return
    const t = setTimeout(() => save(), 1400)
    return () => clearTimeout(t)
  }, [text, state, saveRound, conflict])

  useHotkeys({ 'mod+s': () => save() }, [text])

  const insert = (s: string) => {
    const el = ref.current
    const pos = el?.selectionStart ?? text.length
    const before = text.slice(0, pos).replace(/\/$/, '')
    const next = `${before}${before && !before.endsWith('\n') ? '\n' : ''}• ${s}\n${text.slice(pos)}`
    editVersion.current += 1
    draft.current = next.slice(0, 4000)
    setText(next.slice(0, 4000))
    setState('dirty')
    setTimeout(() => el?.focus(), 10)
  }

  return (
    <Card>
      <CardHeader
        eyebrow="Takip"
        title="Notlar ve izlenecek adımlar"
        actions={
          <span className="flex items-center gap-1.5 text-xs text-muted" aria-live="polite">
            {state === 'saving' && (
              <>
                <LoaderCircle className="size-3.5 animate-spin" /> Kaydediliyor…
              </>
            )}
            {state === 'saved' && (
              <>
                <Check className="size-3.5 text-good" /> Kaydedildi{savedAt ? ` · ${fmt.time(savedAt)}` : ''}
              </>
            )}
            {state === 'dirty' && 'Değişiklik var'}
            {state === 'error' && <span className="text-critical">Kaydedilemedi</span>}
          </span>
        }
      />
      <div className="space-y-3 p-5">
        <Textarea
          ref={ref}
          value={text}
          maxLength={4000}
          rows={7}
          onChange={(e) => {
            editVersion.current += 1
            draft.current = e.target.value
            setText(e.target.value)
            setState('dirty')
          }}
          onBlur={() => state === 'dirty' && save()}
          placeholder="İstenen belgeler, birim yanıtları, sonraki adımlar…  (hazır not için menüyü kullanın)"
          aria-label="Notlar"
        />
        <div className="flex flex-wrap items-center gap-2">
          <Menu>
            <MenuTrigger asChild>
              <Button size="sm" variant="ghost" icon={<MessageSquareText />}>
                Hazır not ekle
              </Button>
            </MenuTrigger>
            <MenuContent className="max-w-sm">
              <MenuLabel>Not şablonları</MenuLabel>
              {snippets.map((s) => (
                <MenuItem key={s} onSelect={() => insert(s)}>
                  {s}
                </MenuItem>
              ))}
            </MenuContent>
          </Menu>
          <span className="tnum ml-auto text-xs text-muted">{text.length} / 4000 · Ctrl S</span>
        </div>
      </div>
      <Dialog
        open={!!conflict}
        onOpenChange={(o) => !o && setConflict(null)}
        size="lg"
        title="Not başka bir pencerede değişti"
        description="Hangi sürümün kalacağını seçin. Diğer sürüm kaybolur."
        footer={
          conflict && (
            <>
              <Button
                variant="ghost"
                onClick={() => {
                  draft.current = conflict.theirs.notes
                  setText(conflict.theirs.notes)
                  setState('saved')
                  setConflict(null)
                }}
              >
                Diğer sürümü kullan
              </Button>
              <Button
                variant="primary"
                onClick={async () => {
                  const mine = conflict.mine
                  setConflict(null)
                  latest.current = conflict.theirs
                  await save(mine)
                }}
              >
                Benim sürümümü kaydet
              </Button>
            </>
          )
        }
      >
        {conflict && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="eyebrow mb-2">Benim sürümüm</p>
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-md border border-line bg-surface-2 p-3 font-sans text-sm">
                {conflict.mine || '—'}
              </pre>
            </div>
            <div>
              <p className="eyebrow mb-2">
                Diğer pencere · {conflict.theirs.actor} · {fmt.time(conflict.theirs.updated_at)}
              </p>
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-md border border-line bg-surface-2 p-3 font-sans text-sm">
                {conflict.theirs.notes || '—'}
              </pre>
            </div>
          </div>
        )}
      </Dialog>
    </Card>
  )
}

export default function CaseDetailPage() {
  const { id = '' } = useParams()
  const nav = useNavigate()
  const q = useCase(id)
  const c = q.data
  const viewers = useViewers(id)
  const pinned = usePrefs((s) => s.pinned)
  const togglePin = usePrefs((s) => s.togglePin)
  const touchRecent = usePrefs((s) => s.touchRecent)
  const snippets = usePrefs((s) => s.noteSnippets)
  const setExportTarget = useActions((s) => s.setExportTarget)
  const setExportOpen = useActions((s) => s.setExportOpen)
  const setPageActions = useActions((s) => s.setPage)
  const [editingTitle, setEditingTitle] = useState(false)
  const [title, setTitle] = useState('')
  const [packetOpen, setPacketOpen] = useState(false)

  const module = c ? moduleOfResult(c.snapshot.result) : 'procurement'
  const cfg = MODULES[module]
  const Icon = MODULE_ICON[module]
  const views = useMemo(() => (c ? findingViews(c.snapshot.result, module) : []), [c, module])
  const checks = useMemo(() => (c ? checkViews(c.snapshot.result, module) : []), [c, module])
  const sum = summary(views, checks)
  const isPinned = pinned.some((p) => p.id === id)

  useEffect(() => {
    if (c) {
      touchRecent({ id: c.id, title: c.title })
      setTitle(c.title)
      setExportTarget(caseTarget(c))
    }
    return () => setExportTarget(null)
  }, [c?.id, c?.revision])

  const exp = (format: 'pdf' | 'docx' | 'xlsx', template: 'full' | 'summary' | 'request' = 'full') => c && quickExport(caseTarget(c), module, format, template)
  const report = () => window.open(endpoints.cases.reportUrl(id), '_blank', 'noopener')
  const rereview = () => nav(`${cfg.route}?saved=${id}`)
  const quick = async (status: CaseStatus, note?: string) => {
    if (!c) return
    const notes = note ? `${c.notes}${c.notes && !c.notes.endsWith('\n') ? '\n' : ''}• ${note}`.slice(0, 4000) : c.notes
    try {
      await updateCase(c, { status, notes })
      toast.success(`Durum: ${caseStatus[status]}`)
    } catch { /* updateCase already reports the failure. */ }
  }
  const packet = async (mode: 'records_only' | 'reasoning_review') => {
    if (!c) return
    try {
      const p = await makePacket(c, mode)
      saveText(packetJson(p), `degerlendirme-${fmt.slug(c.title)}-${mode === 'records_only' ? 'kayitlar' : 'tam'}.json`, 'application/json')
      setPacketOpen(false)
      toast.success('Değerlendirme dosyası hazırlandı', { description: 'Dosyayı değerlendirecek kişiye iletin; “İnsan değerlendirmesi” ekranında açılır.' })
    } catch (e) {
      toast.error('Paket hazırlanamadı', { description: (e as Error).message })
    }
  }

  useEffect(() => {
    if (!c) return
    setPageActions([
      { id: 'report', label: 'Yazdır / PDF kaydet (sunucu raporu)', icon: <Printer />, run: report },
      { id: 'pdf', label: 'PDF rapor indir', icon: <FileDown />, run: () => exp('pdf') },
      { id: 'docx', label: 'Word rapor indir', icon: <FileText />, run: () => exp('docx') },
      { id: 'xlsx', label: 'Excel çalışma kitabı', icon: <FileSpreadsheet />, run: () => exp('xlsx') },
      { id: 'request', label: 'Eksik belge talep yazısı', icon: <Mail />, run: () => exp('docx', 'request') },
      { id: 'rereview', label: 'Güncel kaynaklarla yeniden incele', icon: <RotateCw />, run: rereview },
      { id: 'packet', label: 'İnsan değerlendirmesi için dosya hazırla', icon: <ClipboardCheck />, run: () => setPacketOpen(true) },
      ...caseStatusOrder.filter((s) => s !== c.status).map((s) => ({ id: `st-${s}`, label: `Durum: ${caseStatus[s]}`, run: () => quick(s) })),
    ])
    return () => setPageActions([])
  }, [c?.id, c?.status, c?.revision])

  if (q.isLoading) return <PageSkeleton />
  if (q.isError || !c)
    return (
      <Page>
        <EmptyState icon={<FileSearch />} title="Kayıt bulunamadı" description="Silinmiş veya başka bir kurulumdan gelen bir bağlantı olabilir." action={<Button onClick={() => nav('/dosyalar')}>Kayıtlı dosyalara dön</Button>} />
      </Page>
    )

  return (
    <Page wide>
      {viewers > 0 && (
        <Notice tone="warning" title="Bu kayıt başka bir pencerede de açık" className="mb-5">
          <Users className="hidden" />Aynı anda düzenleme yapılırsa son kaydedilen sürüm geçerli olur; çakışmada seçim yapmanız istenir.
        </Notice>
      )}

      <header className="mb-8 border-b border-line pb-8">
        <div className="eyebrow mb-3 flex flex-wrap items-center gap-2">
          <Icon className="size-3.5 text-brass" /> {cfg.title}
          <span>·</span>
          <span className="font-mono normal-case tracking-normal">{c.id.slice(0, 8)}</span>
          {c.origin === 'backup' && <Badge className="ml-1 normal-case tracking-normal">Yedekten eklendi</Badge>}
        </div>
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="min-w-0 max-w-3xl flex-1">
            {editingTitle ? (
              <form
                onSubmit={async (e) => {
                  e.preventDefault()
                  if (title.trim() && title !== c.title) await updateCase(c, { title: title.trim() }).catch(() => {})
                  setEditingTitle(false)
                }}
              >
                <input
                  autoFocus
                  value={title}
                  maxLength={180}
                  onChange={(e) => setTitle(e.target.value)}
                  onBlur={(e) => e.currentTarget.form?.requestSubmit()}
                  onKeyDown={(e) => e.key === 'Escape' && (setTitle(c.title), setEditingTitle(false))}
                  className="display w-full border-b-2 border-brass bg-transparent text-[2.5rem] text-ink outline-none sm:text-[3rem]"
                  aria-label="İnceleme adı"
                />
              </form>
            ) : (
              <h1 className="display group text-[2.5rem] text-ink sm:text-[3rem]">
                {c.title}
                <button onClick={() => setEditingTitle(true)} className="ml-3 inline-grid size-9 place-items-center rounded-md align-middle text-muted opacity-0 transition-opacity hover:bg-surface-2 group-hover:opacity-100 focus:opacity-100" aria-label="Adı düzenle">
                  <Pencil className="size-4" />
                </button>
              </h1>
            )}
            <p className="mt-3 text-sm text-muted">
              {fmt.dateTime(c.created_at)} tarihinde {c.actor} kaydetti · son güncelleme {fmt.relative(c.updated_at)} · sürüm {c.revision}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Menu>
              <MenuTrigger asChild>
                <Button variant="secondary">
                  <Badge tone={caseStatusTone[c.status]} dot className="border-0 bg-transparent px-0">{caseStatus[c.status]}</Badge>
                  <ChevronDown className="opacity-60" />
                </Button>
              </MenuTrigger>
              <MenuContent>
                <MenuLabel>Takip durumu</MenuLabel>
                {caseStatusOrder.map((s) => (
                  <MenuItem key={s} onSelect={() => quick(s)} disabled={s === c.status}>{caseStatus[s]}</MenuItem>
                ))}
              </MenuContent>
            </Menu>
            <Button icon={<Printer />} onClick={report}>Yazdır / PDF kaydet</Button>
            <Menu>
              <MenuTrigger asChild>
                <Button variant="primary" icon={<FileDown />}>Dışa aktar <ChevronDown className="opacity-60" /></Button>
              </MenuTrigger>
              <MenuContent>
                <MenuItem icon={<FileDown />} onSelect={() => exp('pdf')}>PDF rapor</MenuItem>
                <MenuItem icon={<FileText />} onSelect={() => exp('docx')}>Word rapor</MenuItem>
                <MenuItem icon={<FileSpreadsheet />} onSelect={() => exp('xlsx')}>Excel çalışma kitabı</MenuItem>
                <MenuSep />
                <MenuItem icon={<FileDown />} onSelect={() => exp('pdf', 'summary')}>Yönetici özeti · PDF</MenuItem>
                <MenuItem icon={<Mail />} onSelect={() => exp('docx', 'request')}>Eksik belge talep yazısı · Word</MenuItem>
                <MenuSep />
                <MenuItem icon={<FileDown />} shortcut="Ctrl E" onSelect={() => setExportOpen(true)}>Tüm seçenekler…</MenuItem>
              </MenuContent>
            </Menu>
            <Menu>
              <MenuTrigger asChild>
                <Button variant="ghost" size="icon" aria-label="Diğer işlemler"><ChevronDown /></Button>
              </MenuTrigger>
              <MenuContent>
                <MenuItem icon={<RotateCw />} onSelect={rereview}>Güncel kaynaklarla yeniden incele</MenuItem>
                <MenuItem icon={<ClipboardCheck />} onSelect={() => setPacketOpen(true)}>İnsan değerlendirmesi için dosya hazırla</MenuItem>
                <MenuItem icon={isPinned ? <PinOff /> : <Pin />} onSelect={() => togglePin({ id: c.id, title: c.title })}>{isPinned ? 'Sabitlemeyi kaldır' : 'Kenar çubuğuna sabitle'}</MenuItem>
                <MenuSep />
                <MenuItem icon={<Trash2 />} danger onSelect={() => { deleteWithUndo([c]); nav('/dosyalar') }}>İncelemeyi sil</MenuItem>
              </MenuContent>
            </Menu>
          </div>
        </div>
        <div className="mt-6 flex flex-wrap items-center gap-2">
          <span className="eyebrow mr-1">Hızlı işlem</span>
          <Button size="sm" icon={<Inbox />} onClick={() => quick('awaiting_documents', snippets[0] ?? 'Belge istendi.')} disabled={c.status === 'awaiting_documents'}>Belge iste</Button>
          <Button size="sm" icon={<PlayCircle />} onClick={() => quick('in_review')} disabled={c.status === 'in_review'}>İncelemeye al</Button>
          <Button size="sm" icon={<Archive />} onClick={() => quick('closed', 'İnceleme takibi kapatıldı.')} disabled={c.status === 'closed'}>Kapat</Button>
          <Button size="sm" variant="ghost" icon={<Mail />} onClick={() => exp('docx', 'request')}>Belge talep yazısı</Button>
          <Button size="sm" variant="ghost" icon={<RotateCw />} onClick={rereview}>Yeniden incele</Button>
        </div>
      </header>

      <div className="space-y-6">
        <Notice tone="neutral">
          Kaydedildiği andaki ön inceleme gösteriliyor ({c.snapshot.app_version} · {fmt.dateTime(c.snapshot.created_at)}). “Kapatıldı” durumu hukuki uygunluk kararı değildir.
        </Notice>
        {c.current_compatible === false && (
          <Notice tone="warning" title="Kaynak veya uygulama sürümü değişti" action={<Button size="sm" icon={<RotateCw />} onClick={rereview}>Güncel kaynaklarla yeniden incele</Button>}>
            <CircleAlert className="hidden" />Bu kayıt farklı bir motor veya mevzuat sürümüyle hesaplandı. Güncel sonuç için yeniden inceleyin; eski kayıt değişmez.
          </Notice>
        )}

        <div className="grid gap-6 xl:grid-cols-[1fr_24rem]">
          <div className="min-w-0 space-y-6">
            <Card className="grid grid-cols-2 gap-6 p-5 sm:grid-cols-4">
              <Stat label="İnceleme adayı" value={sum.candidates} tone="serious" />
              <Stat label="Eksik kanıt" value={sum.insufficient} tone="warning" />
              <Stat label="Koşullu şüphe" value={sum.conditional} tone="critical" />
              <Stat label="Kontrol" value={sum.checks} hint={`${sum.quiet} işaretsiz`} />
            </Card>
            <Card className="overflow-hidden">
              <Tabs defaultValue="findings">
                <div className="px-3">
                  <TabsList className="border-b-0">
                    <TabsTrigger value="findings" count={views.length}>Bulgular</TabsTrigger>
                    <TabsTrigger value="checks" count={checks.length}>Kontroller</TabsTrigger>
                  </TabsList>
                </div>
                <div className="border-t border-line">
                  <TabsContent value="findings">
                    <FindingsWorkspace views={views} result={c.snapshot.result} handlers={{ exportCard: (f) => quickExport(caseTarget(c), module, 'pdf', 'cards', [f.id]) }} />
                  </TabsContent>
                  <TabsContent value="checks">
                    <ChecksTable checks={checks} />
                  </TabsContent>
                </div>
              </Tabs>
            </Card>
            {c.snapshot.result.process_review && <ProcessPanel result={c.snapshot.result} readOnly />}
            <Disclaimer />
          </div>
          <aside className="space-y-6">
            <NotesEditor key={c.id} c={c} />
            <Card>
              <CardHeader eyebrow="Geçmiş" title="İşlem geçmişi" />
              <ol className="relative space-y-0 px-5 py-4">
                <span className="absolute bottom-6 left-[1.6rem] top-6 w-px bg-line" aria-hidden />
                {[...c.history].reverse().map((h) => (
                  <li key={h.revision + h.at} className="relative flex gap-3 py-2.5">
                    <span className={cn('relative z-10 mt-0.5 grid size-5 place-items-center rounded-full border bg-surface', h.kind === 'saved' ? 'border-brass text-brass' : 'border-line-strong text-muted')}>
                      <History className="size-3" />
                    </span>
                    <div className="min-w-0 text-sm">
                      <p className="font-semibold text-ink">
                        {h.kind === 'saved' ? 'Kaydedildi' : h.kind === 'restored' ? 'Yedekten eklendi' : 'Güncellendi'}
                        <span className="ml-1.5 font-normal text-muted">· {h.actor}</span>
                      </p>
                      <p className="text-xs text-muted">{fmt.dateTime(h.at)} · sürüm {h.revision}</p>
                      {h.details && Object.keys(h.details).length > 0 && (
                        <p className="mt-1 text-xs text-ink-2">
                          {Object.entries(h.details)
                            .map(([k, v]) => (k === 'status' ? `Durum: ${caseStatus[v as CaseStatus] ?? v}` : k === 'notes' ? 'Not güncellendi' : k === 'title' ? `Ad: ${String(v)}` : `${k}`))
                            .join(' · ')}
                        </p>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </Card>
          </aside>
        </div>
      </div>

      <Dialog
        open={packetOpen}
        onOpenChange={setPacketOpen}
        title="İnsan değerlendirmesi için dosya hazırla"
        description="Dosya bu bilgisayarda üretilir; değerlendirecek kişi “İnsan değerlendirmesi” ekranında açar. Sunucuya gönderilmez."
        size="md"
      >
        <div className="grid gap-3 sm:grid-cols-2">
          {[
            { mode: 'records_only' as const, t: 'Yalnız kayıtlar ve kaynaklar', d: 'Otomatik sonuçlar gizli. Bağımsız ilk görüş için.' },
            { mode: 'reasoning_review' as const, t: 'Otomatik sonuç dahil', d: 'Bulgular, gerekçeler ve model taslakları puanlanır.' },
          ].map((o) => (
            <button key={o.mode} onClick={() => packet(o.mode)} className="rounded-lg border border-line p-4 text-left transition-all hover:-translate-y-0.5 hover:border-brass hover:shadow-soft">
              <ClipboardCheck className="size-5 text-brass" />
              <span className="mt-3 block font-bold text-ink">{o.t}</span>
              <span className="mt-1 block text-sm text-muted">{o.d}</span>
            </button>
          ))}
        </div>
      </Dialog>
    </Page>
  )
}
