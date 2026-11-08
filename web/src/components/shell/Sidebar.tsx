import { NavLink, Link } from 'react-router'
import { PanelLeftClose, PanelLeftOpen, Pin, Clock, ShieldCheck } from 'lucide-react'
import { NAV } from '@/lib/nav'
import { cn } from '@/lib/cn'
import { usePrefs } from '@/stores/prefs'
import { useWorkspace, hasUnsaved } from '@/stores/workspace'
import { Tip } from '@/components/ui/overlay'
import { useProfile } from '@/lib/queries'
import { label as keyLabel } from '@/lib/hotkeys'
import markUrl from '@/assets/mark.svg'

export function BrandMark({ className }: { className?: string }) {
  return <img src={markUrl} alt="" aria-hidden className={className} draggable={false} />
}

export function SidebarNav({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const modules = useWorkspace((s) => s.modules)
  const pinned = usePrefs((s) => s.pinned)
  const recent = usePrefs((s) => s.recent)
  return (
    <nav aria-label="Ana gezinme" className="flex flex-col gap-6" data-tour={collapsed || onNavigate ? undefined : 'nav'}>
      {NAV.map((g) => (
        <div key={g.group}>
          {!collapsed && <p className="mb-2 px-3 text-[0.625rem] font-bold uppercase tracking-[0.18em] text-shell-muted/80">{g.group}</p>}
          <ul className="flex flex-col gap-0.5">
            {g.items.map((it) => {
              const unsaved = it.module ? hasUnsaved(modules[it.module]) : false
              const link = (
                <NavLink
                  to={it.to}
                  end={it.to === '/'}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      'group relative flex h-10 items-center gap-3 rounded-md px-3 text-[0.8125rem] font-semibold text-shell-muted transition-colors duration-200 hover:bg-shell-3 hover:text-shell-ink',
                      isActive && 'bg-shell-3 text-shell-ink',
                      collapsed && 'justify-center px-0',
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span
                        className={cn(
                          'absolute inset-y-2 left-0 w-[2px] rounded-full bg-brass transition-opacity',
                          isActive ? 'opacity-100' : 'opacity-0',
                        )}
                        aria-hidden
                      />
                      <it.icon className={cn('size-[1.05rem] shrink-0', isActive ? 'text-brass' : 'text-shell-muted group-hover:text-shell-ink')} />
                      {!collapsed && <span className="truncate">{it.label}</span>}
                      {unsaved && (
                        <span
                          className={cn('size-1.5 rounded-full bg-brass', collapsed ? 'absolute right-2 top-2' : 'ml-auto')}
                          aria-label="Kaydedilmemiş çalışma"
                        />
                      )}
                    </>
                  )}
                </NavLink>
              )
              return (
                <li key={it.to}>
                  {collapsed ? (
                    <Tip side="right" content={<span>{it.label}{it.hotkey && <span className="ml-2 opacity-60">{keyLabel(it.hotkey)}</span>}</span>}>
                      {link}
                    </Tip>
                  ) : (
                    link
                  )}
                </li>
              )
            })}
          </ul>
        </div>
      ))}
      {!collapsed && (pinned.length > 0 || recent.length > 0) && (
        <div>
          <p className="mb-2 px-3 text-[0.625rem] font-bold uppercase tracking-[0.18em] text-shell-muted/80">
            {pinned.length ? 'Sabitlenenler' : 'Son açılanlar'}
          </p>
          <ul className="flex flex-col gap-0.5">
            {(pinned.length ? pinned : recent.slice(0, 5)).map((c) => (
              <li key={c.id}>
                <Link
                  to={`/dosyalar/${c.id}`}
                  onClick={onNavigate}
                  className="flex h-9 items-center gap-3 rounded-md px-3 text-[0.8125rem] text-shell-muted transition-colors hover:bg-shell-3 hover:text-shell-ink"
                >
                  {pinned.length ? <Pin className="size-3.5 shrink-0 text-brass" /> : <Clock className="size-3.5 shrink-0" />}
                  <span className="truncate">{c.title}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </nav>
  )
}

export function Sidebar() {
  const collapsed = usePrefs((s) => s.sidebarCollapsed)
  const set = usePrefs((s) => s.set)
  const profile = useProfile()
  return (
    <aside
      data-no-print
      className={cn(
        'sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-shell-line bg-shell text-shell-ink transition-[width] duration-300 ease-[var(--ease)] lg:flex',
        collapsed ? 'w-[4.5rem]' : 'w-64',
      )}
    >
      <Link to="/" className={cn('flex items-center gap-3 px-5 pb-6 pt-6', collapsed && 'justify-center px-0')} aria-label="Cerno — Başlangıç">
        <BrandMark className="size-9 shrink-0" />
        {!collapsed && (
          <span className="leading-tight">
            <span className="display block text-[1.9rem] leading-none tracking-[-0.01em] text-shell-ink">Cerno</span>
            <span className="mt-1 block text-[0.625rem] font-semibold uppercase tracking-[0.18em] text-shell-muted">Satın alma · Mevzuat</span>
          </span>
        )}
      </Link>
      <div className="mx-5 mb-5 h-px bg-gradient-to-r from-brass/60 to-transparent" aria-hidden />
      <div className={cn('min-h-0 flex-1 overflow-y-auto pb-4', collapsed ? 'px-3' : 'px-3')}>
        <SidebarNav collapsed={collapsed} />
      </div>
      <div className={cn('flex items-center gap-2 border-t border-shell-line px-4 py-3', collapsed && 'flex-col px-2')}>
        {!collapsed && (
          <div className="flex min-w-0 flex-1 items-center gap-2 text-[0.6875rem] text-shell-muted">
            <ShieldCheck className="size-3.5 shrink-0 text-brass" />
            <span className="truncate">Yerel · Bu bilgisayarda{profile.data ? ` · v${profile.data.app_version}` : ''}</span>
          </div>
        )}
        <Tip side="right" content={`${collapsed ? 'Genişlet' : 'Daralt'} · ${keyLabel('mod+b')}`}>
          <button
            type="button"
            onClick={() => set({ sidebarCollapsed: !collapsed })}
            className="grid size-8 place-items-center rounded-md text-shell-muted hover:bg-shell-3 hover:text-shell-ink"
            aria-label={collapsed ? 'Kenar çubuğunu genişlet' : 'Kenar çubuğunu daralt'}
          >
            {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </button>
        </Tip>
      </div>
    </aside>
  )
}
