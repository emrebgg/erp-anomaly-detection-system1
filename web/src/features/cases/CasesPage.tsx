import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import {
  Search,
  LayoutGrid,
  Rows3,
  FileSpreadsheet,
  FileDown,
  FileText,
  Trash2,
  Pin,
  PinOff,
  MoreHorizontal,
  ExternalLink,
  FolderOpen,
  Bookmark,
  BookmarkPlus,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  ArrowUpDown,
  Table2,
  FileJson,
} from 'lucide-react'
import { toast } from 'sonner'
import { useAllCases, useCases } from '@/lib/queries'
import type { CaseMeta, CaseStatus } from '@/lib/api/types'
import { caseStatus, caseStatusOrder } from "@/lib/labels"
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { usePrefs } from '@/stores/prefs'
import { setStatus, deleteWithUndo, hiddenCases, exportCase } from '@/lib/caseOps'
import { exportTracker } from '@/features/export/engine'
import { endpoints } from '@/lib/api/endpoints'
import { saveJson } from '@/lib/download'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, EmptyState, Input, Skeleton, Field } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import {
  ContextContent,
  ContextItem,
  ContextMenu,
  ContextSep,
  ContextTrigger,
  Dialog,
  Menu,
  MenuContent,
  MenuItem,
  MenuLabel,
  MenuSep,
  MenuTrigger,
  Segmented,
} from '@/components/ui/overlay'

const PAGE = 20
type Sort = 'updated' | 'created' | 'title'

function useDebounced<T>(v: T, ms = 250) {
  const [d, setD] = useState(v)
  useEffect(() => {
    const t = setTimeout(() => setD(v), ms)
    return () => clearTimeout(t)
  }, [v, ms])
  return d
}

function StatusSelect({ c }: { c: CaseMeta }) {
  return (
    <select
      value={c.status}
      onChange={(e) => setStatus(c, e.target.value as CaseStatus).catch(() => {})}
      onClick={(e) => e.stopPropagation()}
      aria-label={`${c.title} durumu`}
      className={cn(
        'h-7 cursor-pointer rounded-full border px-2.5 text-xs font-semibold outline-none transition-colors focus:ring-2 focus:ring-brass/30',
        {
          open: 'border-info/25 bg-info-soft text-info',
          in_review: 'border-brass/30 bg-brass-soft text-brass-strong',
          awaiting_documents: 'border-warning/25 bg-warning-soft text-warning',
          closed: 'border-line bg-surface-2 text-ink-2',
        }[c.status],
      )}
    >
      {caseStatusOrder.map((s) => (
        <option key={s} value={s}>
          {caseStatus[s]}
        </option>
      ))}
    </select>
  )
}

function RowMenu({ c, children }: { c: CaseMeta; children: React.ReactNode }) {
  const nav = useNavigate()
  const pinned = usePrefs((s) => s.pinned)
  const togglePin = usePrefs((s) => s.togglePin)
  const isPinned = pinned.some((p) => p.id === c.id)
  return (
    <ContextMenu>
      <ContextTrigger asChild>{children}</ContextTrigger>
      <ContextContent>
        <ContextItem icon={<ExternalLink />} onSelect={() => nav(`/dosyalar/${c.id}`)}>Aç</ContextItem>
        <ContextItem icon={<FileDown />} onSelect={() => exportCase(c.id, 'pdf')}>PDF rapor</ContextItem>
        <ContextItem icon={<FileText />} onSelect={() => exportCase(c.id, 'docx')}>Word rapor</ContextItem>
        <ContextItem icon={<FileSpreadsheet />} onSelect={() => exportCase(c.id, 'xlsx')}>Excel çalışma kitabı</ContextItem>
        <ContextSep />
        {caseStatusOrder
          .filter((s) => s !== c.status)
          .map((s) => (
            <ContextItem key={s} onSelect={() => setStatus(c, s).catch(() => {})}>
              Durum: {caseStatus[s]}
            </ContextItem>
          ))}
        <ContextSep />
        <ContextItem icon={isPinned ? <PinOff /> : <Pin />} onSelect={() => togglePin({ id: c.id, title: c.title })}>
          {isPinned ? 'Sabitlemeyi kaldır' : 'Kenar çubuğuna sabitle'}
        </ContextItem>
        <ContextItem icon={<Trash2 />} danger onSelect={() => deleteWithUndo([c])}>Sil</ContextItem>
      </ContextContent>
    </ContextMenu>
  )
}

function Board({ q }: { q: string }) {
  const all = useAllCases()
  const [drag, setDrag] = useState<string | null>(null)
  const [over, setOver] = useState<CaseStatus | null>(null)
  const [, force] = useState(0)
  const [optimistic, setOptimistic] = useState<Record<string, CaseStatus>>({})
  const items = (all.data?.items ?? []).filter((c) => !hiddenCases.has(c.id) && (!q || `${c.title} ${c.notes}`.toLocaleLowerCase('tr-TR').includes(q.toLocaleLowerCase('tr-TR'))))
  const statusOf = (c: CaseMeta) => optimistic[c.id] ?? c.status
  if (all.isLoading) return <div className="grid gap-4 md:grid-cols-4">{caseStatusOrder.map((s) => <Skeleton key={s} className="h-72" />)}</div>
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {caseStatusOrder.map((s) => {
        const col = items.filter((c) => statusOf(c) === s)
        return (
          <section
            key={s}
            aria-label={caseStatus[s]}
            onDragOver={(e) => {
              e.preventDefault()
              setOver(s)
            }}
            onDragLeave={() => setOver(null)}
            onDrop={async (e) => {
              e.preventDefault()
              setOver(null)
              const c = items.find((x) => x.id === drag)
              setDrag(null)
              if (!c || statusOf(c) === s) return
              setOptimistic((o) => ({ ...o, [c.id]: s }))
              try {
                await setStatus(c, s)
              } catch {
              } finally {
                setOptimistic((o) => {
                  const n = { ...o }
                  delete n[c.id]
                  return n
                })
                force((x) => x + 1)
              }
            }}
            className={cn('flex min-h-80 flex-col rounded-xl border bg-surface-2/40 transition-colors', over === s ? 'border-brass bg-brass-soft/40' : 'border-line')}
          >
            <header className="flex items-center justify-between px-4 py-3">
              <span className="flex items-center gap-2 text-sm font-bold text-ink">
                <span className={cn('size-2 rounded-full', { open: 'bg-info', in_review: 'bg-brass', awaiting_documents: 'bg-warning', closed: 'bg-line-strong' }[s])} />
                {caseStatus[s]}
              </span>
              <span className="tnum text-xs font-semibold text-muted">{col.length}</span>
            </header>
            <ul className="flex flex-1 flex-col gap-2 px-3 pb-3">
              {col.map((c) => (
                <RowMenu key={c.id} c={c}>
                  <li
                    draggable
                    onDragStart={() => setDrag(c.id)}
                    onDragEnd={() => setDrag(null)}
                    className={cn('cursor-grab rounded-lg border border-line bg-surface p-3 shadow-sm transition-all hover:border-line-strong hover:shadow-soft active:cursor-grabbing', drag === c.id && 'opacity-40')}
                  >
                    <Link to={`/dosyalar/${c.id}`} className="block text-sm font-semibold leading-snug text-ink hover:text-brass" draggable={false}>
                      {c.title}
                    </Link>
                    {c.notes && <p className="mt-1 line-clamp-2 text-xs text-muted">{c.notes}</p>}
                    <p className="mt-2 text-[0.6875rem] text-muted">{fmt.relative(c.updated_at)} · {c.actor}</p>
                  </li>
                </RowMenu>
              ))}
              {!col.length && <li className="grid flex-1 place-items-center rounded-lg border border-dashed border-line px-3 py-8 text-center text-xs text-muted">Kartları buraya sürükleyin</li>}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

export default function CasesPage() {
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const view = usePrefs((s) => s.casesView)
  const savedViews = usePrefs((s) => s.savedViews)
  const pinned = usePrefs((s) => s.pinned)
  const togglePin = usePrefs((s) => s.togglePin)
  const setPrefs = usePrefs((s) => s.set)
  const [q, setQ] = useState(params.get('q') ?? '')
  const dq = useDebounced(q)
  const status = (params.get('status') ?? '') as CaseStatus | ''
  const sort = (params.get('sort') ?? 'updated') as Sort
  const page = Number(params.get('page') ?? 0)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [, rerender] = useState(0)
  const [naming, setNaming] = useState(false)
  const [viewName, setViewName] = useState('')
  const [bulkBusy, setBulkBusy] = useState(false)

  const setParam = (k: string, v: string) => {
    const p = new URLSearchParams(params)
    if (v) p.set(k, v)
    else p.delete(k)
    if (k !== 'page') p.delete('page')
    setParams(p, { replace: true })
  }
  useEffect(() => {
    if (dq !== (params.get('q') ?? '')) setParam('q', dq)
  }, [dq])

  const list = useCases({ q: dq, status, limit: PAGE, offset: page * PAGE })
  const counts = list.data?.counts
  const totalAll = counts ? caseStatusOrder.reduce((n, s) => n + counts[s], 0) : 0
  const items = useMemo(() => {
    const arr = (list.data?.items ?? []).filter((c) => !hiddenCases.has(c.id))
    if (sort === 'title') arr.sort((a, b) => a.title.localeCompare(b.title, 'tr'))
    else if (sort === 'created') arr.sort((a, b) => b.created_at.localeCompare(a.created_at))
    return arr
  }, [list.data, sort])
  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE))
  const selectedItems = items.filter((c) => selected.has(c.id))

  const bulkStatus = async (s: CaseStatus) => {
    setBulkBusy(true)
    let ok = 0
    for (const c of selectedItems) {
      try {
        await setStatus(c, s)
        ok++
      } catch {
      }
    }
    setBulkBusy(false)
    setSelected(new Set())
    toast.success(`${ok} kaydın durumu güncellendi`)
  }
  const bulkJson = async () => {
    setBulkBusy(true)
    const out = []
    for (const c of selectedItems) out.push(await endpoints.cases.get(c.id))
    saveJson(out, `secili-incelemeler-${fmt.today()}.json`)
    setBulkBusy(false)
  }
  const tracker = async (format: 'xlsx' | 'pdf' | 'csv') => {
    const source = selectedItems.length ? selectedItems : (await endpoints.cases.list({ q: dq, status, limit: 100 })).items
    exportTracker(format, source, (s) => caseStatus[s as CaseStatus] ?? s)
  }

  return (
    <Page wide>
      <PageHeader
        eyebrow={<><FolderOpen className="size-3.5 text-brass" /> Çalışma alanı</>}
        title="Kayıtlı incelemeler"
        lead="Kaydettiğiniz incelemeleri arayın, durumunu takip edin, not ekleyin ve rapor alın. Kayıtlar bu bilgisayarda saklanır."
        actions={
          <>
            <Button asChild variant="secondary"><Link to="/fatura-dosyalari">Fatura inceleme dosyaları</Link></Button>
            <Menu>
              <MenuTrigger asChild>
                <Button icon={<FileSpreadsheet />}>Takip çizelgesi</Button>
              </MenuTrigger>
              <MenuContent>
                <MenuLabel>{selectedItems.length ? `${selectedItems.length} seçili kayıt` : 'Filtredeki kayıtlar'}</MenuLabel>
                <MenuItem icon={<FileSpreadsheet />} onSelect={() => tracker('xlsx')}>Excel</MenuItem>
                <MenuItem icon={<FileDown />} onSelect={() => tracker('pdf')}>PDF</MenuItem>
                <MenuItem icon={<Table2 />} onSelect={() => tracker('csv')}>CSV</MenuItem>
              </MenuContent>
            </Menu>
            <Button variant="primary" icon={<Sparkles />} onClick={() => nav('/satin-alma-inceleme?new=1')}>Yeni inceleme</Button>
          </>
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative min-w-64 flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Başlık veya not ara…" className="pl-9" aria-label="Kayıtlarda ara" />
        </div>
        {view === 'table' && (
          <Segmented
            label="Durum filtresi"
            value={status || 'all'}
            onChange={(v) => setParam('status', v === 'all' ? '' : v)}
            options={[{ value: 'all', label: 'Tümü', count: totalAll }, ...caseStatusOrder.map((s) => ({ value: s, label: caseStatus[s], count: counts?.[s] }))]}
          />
        )}
        <div className="ml-auto flex min-w-0 flex-wrap items-center gap-2">
          <Menu>
            <MenuTrigger asChild>
              <Button size="sm" variant="ghost" icon={<Bookmark />}>Görünümler</Button>
            </MenuTrigger>
            <MenuContent>
              <MenuLabel>Kayıtlı görünümler</MenuLabel>
              {!savedViews.length && <p className="px-2.5 py-2 text-xs text-muted">Henüz görünüm yok.</p>}
              {savedViews.map((v) => (
                <div key={v.id} className="flex items-center">
                  <MenuItem onSelect={() => { setQ(v.q); setParams(new URLSearchParams(Object.entries({ q: v.q, status: v.status, sort: v.sort }).filter(([, x]) => x)), { replace: true }) }}>
                    {v.name}
                  </MenuItem>
                  <button className="mr-1 grid size-7 place-items-center rounded text-muted hover:text-critical" aria-label={`${v.name} görünümünü sil`} onClick={() => setPrefs({ savedViews: savedViews.filter((x) => x.id !== v.id) })}>
                    <Trash2 className="size-3.5" />
                  </button>
                </div>
              ))}
              <MenuSep />
              <MenuItem icon={<BookmarkPlus />} onSelect={() => setNaming(true)}>Bu görünümü kaydet</MenuItem>
            </MenuContent>
          </Menu>
          <Menu>
            <MenuTrigger asChild>
              <Button size="sm" variant="ghost" icon={<ArrowUpDown />}>
                {sort === 'updated' ? 'Son güncelleme' : sort === 'created' ? 'Oluşturma' : 'Başlık'}
              </Button>
            </MenuTrigger>
            <MenuContent className="min-w-44">
              <MenuItem onSelect={() => setParam('sort', '')}>Son güncelleme</MenuItem>
              <MenuItem onSelect={() => setParam('sort', 'created')}>Oluşturma tarihi</MenuItem>
              <MenuItem onSelect={() => setParam('sort', 'title')}>Başlık (A–Z)</MenuItem>
            </MenuContent>
          </Menu>
          <Segmented
            size="sm"
            label="Görünüm"
            value={view}
            onChange={(v) => setPrefs({ casesView: v })}
            options={[
              { value: 'table', label: 'Tablo', icon: <Rows3 /> },
              { value: 'board', label: 'Pano', icon: <LayoutGrid /> },
            ]}
          />
        </div>
      </div>

      {view === 'board' ? (
        <Board q={dq} />
      ) : (
        <Card className="overflow-hidden">
          {selectedItems.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 border-b border-line bg-brass-soft/50 px-4 py-2.5 text-sm">
              <span className="font-semibold text-ink">{selectedItems.length} seçili</span>
              <span className="mx-2 h-4 w-px bg-line-strong" />
              <Menu>
                <MenuTrigger asChild>
                  <Button size="sm" variant="ghost" loading={bulkBusy}>Durum değiştir</Button>
                </MenuTrigger>
                <MenuContent>
                  {caseStatusOrder.map((s) => <MenuItem key={s} onSelect={() => bulkStatus(s)}>{caseStatus[s]}</MenuItem>)}
                </MenuContent>
              </Menu>
              <Button size="sm" variant="ghost" icon={<FileJson />} onClick={bulkJson} loading={bulkBusy}>JSON dışa aktar</Button>
              <Button size="sm" variant="ghost" icon={<FileSpreadsheet />} onClick={() => tracker('xlsx')}>Çizelge</Button>
              <Button size="sm" variant="danger-ghost" icon={<Trash2 />} onClick={() => { deleteWithUndo(selectedItems, () => rerender((x) => x + 1)); setSelected(new Set()) }}>Sil</Button>
              <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setSelected(new Set())}>Seçimi temizle</Button>
            </div>
          )}
          {list.isLoading ? (
            <div className="space-y-2 p-5">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>
          ) : !items.length ? (
            <EmptyState
              icon={<FolderOpen />}
              title={dq || status ? 'Bu aramaya uygun kayıt yok.' : 'Henüz kayıtlı inceleme yok.'}
              description={dq || status ? 'Arama ifadesini veya durum filtresini değiştirin.' : 'Bir inceleme çalıştırıp “İncelemeyi kaydet” ile buraya ekleyin.'}
              action={
                dq || status ? (
                  <Button size="sm" onClick={() => { setQ(''); setParams(new URLSearchParams(), { replace: true }) }}>Filtreleri temizle</Button>
                ) : (
                  <Button size="sm" variant="primary" icon={<Sparkles />} onClick={() => nav('/satin-alma-inceleme?example=line_signals')}>Örnekle dene</Button>
                )
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-surface-2/60 text-left text-[0.6875rem] uppercase tracking-wide text-muted">
                  <tr>
                    <th className="w-10 px-4 py-2.5">
                      <input type="checkbox" aria-label="Tümünü seç" className="size-4 accent-[var(--brass)]" checked={selected.size === items.length} onChange={(e) => setSelected(e.target.checked ? new Set(items.map((i) => i.id)) : new Set())} />
                    </th>
                    <th className="px-2 py-2.5">İnceleme</th>
                    <th className="px-4 py-2.5">Durum</th>
                    <th className="hidden px-4 py-2.5 md:table-cell">Son güncelleme</th>
                    <th className="hidden px-4 py-2.5 lg:table-cell">Kaydeden</th>
                    <th className="w-24 px-4 py-2.5" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {items.map((c, i) => {
                    const isPinned = pinned.some((p) => p.id === c.id)
                    return (
                      <RowMenu key={c.id} c={c}>
                        <tr
                          className={cn('group animate-fade cursor-pointer transition-colors hover:bg-surface-2/50', selected.has(c.id) && 'bg-brass-soft/30')}
                          style={{ animationDelay: `${i * 18}ms` }}
                          onClick={() => nav(`/dosyalar/${c.id}`)}
                        >
                          <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                            <input
                              type="checkbox"
                              aria-label={`${c.title} seç`}
                              className="size-4 accent-[var(--brass)]"
                              checked={selected.has(c.id)}
                              onChange={(e) => {
                                const n = new Set(selected)
                                if (e.target.checked) n.add(c.id)
                                else n.delete(c.id)
                                setSelected(n)
                              }}
                            />
                          </td>
                          <td className="max-w-md px-2 py-3">
                            <Link to={`/dosyalar/${c.id}`} onClick={(e) => e.stopPropagation()} className="flex items-center gap-2 font-semibold text-ink hover:text-brass">
                              {isPinned && <Pin className="size-3.5 shrink-0 text-brass" />}
                              <span className="truncate">{c.title}</span>
                              {c.origin === 'backup' && <Badge className="h-5 text-[0.625rem]">Yedekten</Badge>}
                            </Link>
                            {c.notes && <p className="mt-0.5 truncate text-xs text-muted">{c.notes}</p>}
                          </td>
                          <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                            <StatusSelect c={c} />
                          </td>
                          <td className="hidden whitespace-nowrap px-4 py-3 text-muted md:table-cell" title={fmt.dateTime(c.updated_at)}>{fmt.relative(c.updated_at)}</td>
                          <td className="hidden px-4 py-3 text-muted lg:table-cell">{c.actor}</td>
                          <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                            <div className="flex items-center justify-end gap-1 opacity-70 transition-opacity group-hover:opacity-100">
                              <Button size="icon-sm" variant="ghost" aria-label="PDF rapor" onClick={() => exportCase(c.id, 'pdf')}><FileDown /></Button>
                              <Menu>
                                <MenuTrigger asChild>
                                  <Button size="icon-sm" variant="ghost" aria-label="Diğer işlemler"><MoreHorizontal /></Button>
                                </MenuTrigger>
                                <MenuContent>
                                  <MenuItem icon={<ExternalLink />} onSelect={() => nav(`/dosyalar/${c.id}`)}>Aç</MenuItem>
                                  <MenuItem icon={<FileText />} onSelect={() => exportCase(c.id, 'docx')}>Word rapor</MenuItem>
                                  <MenuItem icon={<FileSpreadsheet />} onSelect={() => exportCase(c.id, 'xlsx')}>Excel çalışma kitabı</MenuItem>
                                  <MenuItem icon={<FileText />} onSelect={() => exportCase(c.id, 'docx', 'request')}>Belge talep yazısı</MenuItem>
                                  <MenuItem icon={<ExternalLink />} onSelect={() => window.open(endpoints.cases.reportUrl(c.id), '_blank', 'noopener')}>Yazdırılabilir rapor</MenuItem>
                                  <MenuSep />
                                  <MenuItem icon={isPinned ? <PinOff /> : <Pin />} onSelect={() => togglePin({ id: c.id, title: c.title })}>{isPinned ? 'Sabitlemeyi kaldır' : 'Sabitle'}</MenuItem>
                                  <MenuItem icon={<Trash2 />} danger onSelect={() => deleteWithUndo([c], () => rerender((x) => x + 1))}>Sil</MenuItem>
                                </MenuContent>
                              </Menu>
                            </div>
                          </td>
                        </tr>
                      </RowMenu>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
          {pages > 1 && (
            <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-muted">
              <span className="tnum">{list.data?.total} kayıttan {page * PAGE + 1}–{Math.min((page + 1) * PAGE, list.data?.total ?? 0)}</span>
              <div className="flex items-center gap-1">
                <Button size="icon-sm" variant="ghost" aria-label="Önceki sayfa" disabled={page === 0} onClick={() => setParam('page', String(page - 1))}><ChevronLeft /></Button>
                <span className="tnum px-2">{page + 1} / {pages}</span>
                <Button size="icon-sm" variant="ghost" aria-label="Sonraki sayfa" disabled={page + 1 >= pages} onClick={() => setParam('page', String(page + 1))}><ChevronRight /></Button>
              </div>
            </div>
          )}
        </Card>
      )}

      <Dialog
        open={naming}
        onOpenChange={setNaming}
        title="Görünümü kaydet"
        description="Arama, durum filtresi ve sıralama birlikte saklanır."
        size="sm"
        footer={
          <Button
            variant="primary"
            disabled={!viewName.trim()}
            onClick={() => {
              setPrefs({ savedViews: [...savedViews, { id: crypto.randomUUID(), name: viewName.trim(), q: dq, status, sort }] })
              setNaming(false)
              setViewName('')
              toast.success('Görünüm kaydedildi')
            }}
          >
            Kaydet
          </Button>
        }
      >
        <Field label="Görünüm adı" htmlFor="view-name">
          <Input id="view-name" autoFocus value={viewName} onChange={(e) => setViewName(e.target.value)} placeholder="ör. Belge bekleyen hastane dosyaları" />
        </Field>
      </Dialog>
    </Page>
  )
}
