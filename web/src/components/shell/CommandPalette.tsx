import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { Command } from 'cmdk'
import * as D from '@radix-ui/react-dialog'
import { FileText, Search, CornerDownLeft, Clock, Pin, BookOpen } from 'lucide-react'
import { useActions } from '@/stores/actions'
import { useGlobalActions } from '@/lib/globalActions'
import { navFor } from '@/lib/nav'
import { usePrefs } from '@/stores/prefs'
import { useCases } from '@/lib/queries'
import { caseStatus } from '@/lib/labels'
import { label as keyLabel } from '@/lib/hotkeys'
import { Kbd } from '@/components/ui/primitives'
import { fmt } from '@/lib/format'

const group = '[&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:text-muted [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1.5 [&_[cmdk-group-heading]]:pt-3'
const item =
  'flex h-11 cursor-pointer items-center gap-3 rounded-md px-3 text-sm text-ink-2 aria-selected:bg-surface-2 aria-selected:text-ink [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-muted aria-selected:[&_svg]:text-brass'

function useDebounced<T>(v: T, ms = 200) {
  const [d, setD] = useState(v)
  useEffect(() => {
    const t = setTimeout(() => setD(v), ms)
    return () => clearTimeout(t)
  }, [v, ms])
  return d
}

export function CommandPalette() {
  const open = useActions((s) => s.palette)
  const setOpen = useActions((s) => s.setPalette)
  const page = useActions((s) => s.page)
  const actions = useGlobalActions()
  const nav = useNavigate()
  const mode = usePrefs((s) => s.mode)
  const recent = usePrefs((s) => s.recent)
  const pinned = usePrefs((s) => s.pinned)
  const navItems = useMemo(() => navFor(mode).flatMap((g) => g.items), [mode])
  const [q, setQ] = useState('')
  const dq = useDebounced(q.trim())
  const cases = useCases({ q: dq, limit: 8 })
  const showCases = open && dq.length >= 2

  useEffect(() => {
    if (!open) setQ('')
  }, [open])

  const run = (fn: () => void) => {
    setOpen(false)
    setTimeout(fn, 10)
  }

  const groups = useMemo(() => {
    const m = new Map<string, typeof actions>()
    for (const a of actions) m.set(a.group, [...(m.get(a.group) ?? []), a])
    return [...m.entries()]
  }, [actions])

  return (
    <D.Root open={open} onOpenChange={setOpen}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-[var(--overlay)] backdrop-blur-[2px] data-[state=open]:animate-fade" />
        <D.Content
          className="fixed left-1/2 top-[12vh] z-50 w-[calc(100vw-2rem)] max-w-2xl -translate-x-1/2 overflow-hidden rounded-xl border border-line bg-surface shadow-float data-[state=open]:animate-rise"
          aria-describedby={undefined}
        >
          <D.Title className="sr-only">Komut paleti</D.Title>
          <Command label="Komut paleti" loop className="flex flex-col" shouldFilter>
            <div className="flex items-center gap-3 border-b border-line px-4">
              <Search className="size-4 shrink-0 text-muted" />
              <Command.Input
                value={q}
                onValueChange={setQ}
                autoFocus
                placeholder="Ekran, işlem veya kayıtlı inceleme ara…"
                className="h-14 flex-1 bg-transparent text-[0.9375rem] text-ink outline-none placeholder:text-muted"
              />
              <Kbd className="text-muted">Esc</Kbd>
            </div>
            <Command.List className="max-h-[56vh] overflow-y-auto p-2">
              <Command.Empty className="px-3 py-10 text-center text-sm text-muted">
                Sonuç yok. Mevzuatta aramak için{' '}
                <button className="font-semibold text-brass hover:underline" onClick={() => run(() => nav(`/mevzuat?q=${encodeURIComponent(q)}`))}>
                  “{q}” ile mevzuatta ara
                </button>
              </Command.Empty>

              {page.length > 0 && (
                <Command.Group heading="Bu ekran" className={group}>
                  {page
                    .filter((a) => !a.disabled)
                    .map((a) => (
                      <Command.Item key={a.id} value={`${a.label} ${a.keywords ?? ''}`} onSelect={() => run(a.run)} className={item}>
                        {a.icon}
                        <span className="flex-1">{a.label}</span>
                        {a.shortcut && <span className="font-mono text-[0.6875rem] text-muted">{keyLabel(a.shortcut)}</span>}
                      </Command.Item>
                    ))}
                </Command.Group>
              )}

              {showCases && (cases.data?.items.length ?? 0) > 0 && (
                <Command.Group heading="Kayıtlı incelemeler" className={group}>
                  {cases.data!.items.map((c) => (
                    <Command.Item key={c.id} value={`kayıt ${c.title} ${c.notes} ${c.id}`} onSelect={() => run(() => nav(`/dosyalar/${c.id}`))} className={item}>
                      <FileText />
                      <span className="flex-1 truncate">{c.title}</span>
                      <span className="text-xs text-muted">{caseStatus[c.status]} · {fmt.relative(c.updated_at)}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              {!q && (pinned.length > 0 || recent.length > 0) && (
                <Command.Group heading="Son açılanlar" className={group}>
                  {[...pinned, ...recent.filter((r) => !pinned.some((p) => p.id === r.id))].slice(0, 6).map((c) => (
                    <Command.Item key={c.id} value={`son ${c.title} ${c.id}`} onSelect={() => run(() => nav(`/dosyalar/${c.id}`))} className={item}>
                      {pinned.some((p) => p.id === c.id) ? <Pin /> : <Clock />}
                      <span className="flex-1 truncate">{c.title}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              <Command.Group heading="Git" className={group}>
                {navItems.map((n) => (
                  <Command.Item key={n.to} value={`git ${n.label} ${n.description ?? ''}`} onSelect={() => run(() => nav(n.to))} className={item}>
                    <n.icon />
                    <span className="flex-1">{n.label}</span>
                    {n.hotkey && <span className="font-mono text-[0.6875rem] text-muted">{keyLabel(n.hotkey)}</span>}
                  </Command.Item>
                ))}
              </Command.Group>

              {groups.map(([g, list]) => (
                <Command.Group key={g} heading={g} className={group}>
                  {list.map((a) => (
                    <Command.Item key={a.id} value={`${a.label} ${a.keywords ?? ''}`} onSelect={() => run(a.run)} className={item}>
                      {a.icon}
                      <span className="flex-1">{a.label}</span>
                      {a.shortcut && <span className="font-mono text-[0.6875rem] text-muted">{keyLabel(a.shortcut)}</span>}
                    </Command.Item>
                  ))}
                </Command.Group>
              ))}

              {q.trim().length >= 3 && (
                <Command.Group heading="Mevzuat" className={group}>
                  <Command.Item value={`mevzuat ara ${q}`} onSelect={() => run(() => nav(`/mevzuat?q=${encodeURIComponent(q.trim())}`))} className={item}>
                    <BookOpen />
                    <span className="flex-1">“{q.trim()}” için mevzuatta ara</span>
                  </Command.Item>
                </Command.Group>
              )}
            </Command.List>
            <div className="flex items-center justify-between gap-4 border-t border-line bg-surface-2/60 px-4 py-2.5 text-xs text-muted">
              <span className="flex items-center gap-1.5">
                <Kbd>↑</Kbd>
                <Kbd>↓</Kbd> gezin
                <Kbd className="ml-2">
                  <CornerDownLeft className="size-3" />
                </Kbd>{' '}
                çalıştır
              </span>
              <span>Cerno</span>
            </div>
          </Command>
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}
