import { useId } from 'react'
import { NavLink, Link, useLocation } from 'react-router'
import { PanelLeftClose, PanelLeftOpen, Pin, Clock, ShieldCheck, ChevronDown } from 'lucide-react'
import { navFor, routeMode, type NavItem } from '@/lib/nav'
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

function NavRow({ it, collapsed, onNavigate }: { it: NavItem; collapsed: boolean; onNavigate?: () => void }) {
  const modules = useWorkspace((s) => s.modules)
  const unsaved = it.module ? hasUnsaved(modules[it.module]) : false
  const link = (
    <NavLink
      to={it.to}
      end={it.to === '/' || it.to === '/arastirma'}
      onClick={onNavigate}
      aria-label={collapsed ? it.label + (unsaved ? ' (kaydedilmemiş çalışma)' : '') : undefined}
      className={({ isActive }) =>
        cn(
          'group relative flex h-9 items-center gap-3 rounded-md px-3 text-[0.8125rem] font-medium text-shell-muted transition-colors duration-150 hover:bg-shell-3 hover:text-shell-ink',
          isActive && 'bg-shell-3 font-semibold text-shell-ink',
          collapsed && 'justify-center px-0',
        )
      }
    >
      {({ isActive }) => (
        <>
          <it.icon className={cn('size-4 shrink-0', isActive ? 'text-brass' : 'text-shell-muted group-hover:text-shell-ink')} />
          {!collapsed && <span className="truncate">{it.label}</span>}
          {unsaved && (
            <>
              <span className={cn('size-1.5 rounded-full bg-brass', collapsed ? 'absolute right-2 top-2' : 'ml-auto')} aria-hidden />
              <span className="sr-only"> (kaydedilmemiş çalışma)</span>
            </>
          )}
        </>
      )}
    </NavLink>
  )
  return (
    <li>
      {collapsed ? (
        <Tip side="right" content={<span>{it.label}{it.hotkey && <span className="ml-2 opacity-60">{keyLabel(it.hotkey)}</span>}</span>}>
          {link}
        </Tip>
      ) : (
        link
      )}
    </li>
  )
}

const groupLabel = 'px-3 text-xs font-semibold text-shell-muted'

export function SidebarNav({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation()
  const mode = usePrefs((s) => s.mode)
  const pinned = usePrefs((s) => s.pinned)
  const recent = usePrefs((s) => s.recent)
  const researchOpen = usePrefs((s) => s.researchOpen)
  const set = usePrefs((s) => s.set)
  const inResearch = routeMode(pathname) === 'research'
  const uid = useId()
  return (
    <nav aria-label="Ana gezinme" className="flex flex-col gap-5" data-tour={collapsed || onNavigate ? undefined : 'nav'}>
      {navFor(mode).map((g) => {
        const open = !g.collapsible || researchOpen || inResearch || collapsed
        const listId = `${uid}-nav-${g.id}`
        return (
          <div key={g.id}>
            {g.group && !collapsed && !g.collapsible && <p className={cn(groupLabel, 'mb-1.5')}>{g.group}</p>}
            {g.group && !collapsed && g.collapsible && (
              <button
                type="button"
                onClick={() => set({ researchOpen: !open })}
                aria-expanded={open}
                aria-controls={open ? listId : undefined}
                disabled={inResearch}
                className={cn(groupLabel, 'mb-1.5 flex h-6 w-full items-center justify-between rounded-md hover:text-shell-ink disabled:cursor-default disabled:hover:text-shell-muted')}
              >
                <span>{g.group}</span>
                {!inResearch && <ChevronDown className={cn('size-3.5 transition-transform duration-200', !open && '-rotate-90')} aria-hidden />}
              </button>
            )}
            {collapsed && g.group && <div className="mx-3 mb-2 h-px bg-shell-line" aria-hidden />}
            {open && (
              <ul id={listId} className="flex flex-col gap-px">
                {g.items.map((it) => (
                  <NavRow key={it.to} it={it} collapsed={collapsed} onNavigate={onNavigate} />
                ))}
              </ul>
            )}
          </div>
        )
      })}
      {!collapsed && (pinned.length > 0 || recent.length > 0) && (
        <div>
          <p className={cn(groupLabel, 'mb-1.5')}>{pinned.length ? 'Sabitlenenler' : 'Son açılanlar'}</p>
          <ul className="flex flex-col gap-px">
            {(pinned.length ? pinned : recent.slice(0, 5)).map((c) => (
              <li key={c.id}>
                <Link
                  to={`/dosyalar/${c.id}`}
                  onClick={onNavigate}
                  className="flex h-8 items-center gap-3 rounded-md px-3 text-[0.8125rem] text-shell-muted transition-colors hover:bg-shell-3 hover:text-shell-ink"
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
  const mode = usePrefs((s) => s.mode)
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
      <Link to={mode === 'user' ? '/basla' : '/'} className={cn('flex items-center gap-3 px-5 pb-5 pt-5', collapsed && 'justify-center px-0')} aria-label={collapsed ? 'Cerno, ana sayfa' : undefined}>
        <BrandMark className="size-8 shrink-0" />
        {!collapsed && (
          <span className="leading-tight">
            <span className="wordmark block text-[1.6rem] text-shell-ink">Cerno</span>
            <span className="mt-0.5 block text-xs text-shell-muted">Satın alma incelemesi</span>
          </span>
        )}
      </Link>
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
