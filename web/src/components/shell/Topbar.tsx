import { Link, useLocation, useNavigate } from 'react-router'
import { Search, Menu as MenuIcon, ChevronRight, Plus, Sun, Moon, Monitor, Archive, Settings2, ArrowUpDown } from 'lucide-react'
import { useState } from 'react'
import { isAdminOnly, normalizePath, pageTitle, routeMode } from '@/lib/nav'
import { Button } from '@/components/ui/button'
import { Kbd } from '@/components/ui/primitives'
import { Menu, MenuContent, MenuItem, MenuLabel, MenuSep, MenuTrigger, Sheet, Tip, MenuCheck } from '@/components/ui/overlay'
import { useActions } from '@/stores/actions'
import { usePrefs, type QuickActionId } from '@/stores/prefs'
import { MOD, label as keyLabel } from '@/lib/hotkeys'
import { ModelBadge } from './ModelBadge'
import { SidebarNav, BrandMark } from './Sidebar'
import { MODULE_LIST } from '@/lib/modules'
import { MODULE_ICON } from '@/lib/nav'
import { useGlobalActions, QUICK_ACTIONS, downloadBackup } from '@/lib/globalActions'
import { useWorkspace, hasUnsaved } from '@/stores/workspace'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'

function BackupReminder() {
  const last = usePrefs((s) => s.lastBackupAt)
  const stale = !last || Date.now() - new Date(last).getTime() > 7 * 86400_000
  if (!stale) return null
  return (
    <Tip content={last ? `Son yedek ${fmt.relative(last)}. Düzenli yedek önerilir.` : 'Henüz yedek alınmadı.'}>
      <button
        type="button"
        onClick={downloadBackup}
        aria-label="Yedek al"
        className="hidden h-9 items-center gap-1.5 rounded-md border border-warning/30 bg-warning-soft px-2.5 text-xs font-semibold text-warning transition-colors hover:border-warning/60 md:inline-flex"
      >
        <Archive className="size-3.5" />
        <span className="hidden whitespace-nowrap 2xl:inline">Yedek al</span>
      </button>
    </Tip>
  )
}

function UnsavedIndicator() {
  const modules = useWorkspace((s) => s.modules)
  const nav = useNavigate()
  const pending = MODULE_LIST.filter((m) => hasUnsaved(modules[m.key]))
  if (!pending.length) return null
  return (
    <Menu>
      <MenuTrigger asChild>
        <button
          type="button"
          className="inline-flex h-9 items-center gap-2 rounded-md px-2.5 text-xs font-semibold text-brass transition-colors hover:bg-brass-soft"
          aria-label={`${pending.length} kaydedilmemiş çalışma`}
        >
          <span className="inline-flex size-2 rounded-full bg-brass" aria-hidden />
          <span className="hidden md:inline">Kaydedilmedi</span>
        </button>
      </MenuTrigger>
      <MenuContent>
        <MenuLabel>Kaydedilmemiş çalışmalar</MenuLabel>
        {pending.map((m) => {
          const Icon = MODULE_ICON[m.key]
          return (
            <MenuItem key={m.key} icon={<Icon />} onSelect={() => nav(m.route)}>
              {m.title}
            </MenuItem>
          )
        })}
        <MenuSep />
        <p className="px-2.5 py-1.5 text-xs text-muted">Sayfa yenilenirse çalışma taslak olarak geri yüklenebilir; kalıcı kayıt için “İncelemeyi kaydet”.</p>
      </MenuContent>
    </Menu>
  )
}

function ThemeMenu() {
  const theme = usePrefs((s) => s.theme)
  const set = usePrefs((s) => s.set)
  const Icon = theme === 'dark' ? Moon : theme === 'light' ? Sun : Monitor
  return (
    <Menu>
      <Tip content={`Tema · ${keyLabel('mod+shift+l')}`}>
        <MenuTrigger asChild>
          <Button variant="ghost" size="icon" aria-label="Tema seç">
            <Icon />
          </Button>
        </MenuTrigger>
      </Tip>
      <MenuContent className="min-w-44">
        <MenuItem icon={<Sun />} onSelect={() => set({ theme: 'light' })}>Açık</MenuItem>
        <MenuItem icon={<Moon />} onSelect={() => set({ theme: 'dark' })}>Koyu</MenuItem>
        <MenuItem icon={<Monitor />} onSelect={() => set({ theme: 'system' })}>Sistem</MenuItem>
      </MenuContent>
    </Menu>
  )
}

function QuickBar() {
  const ids = usePrefs((s) => s.quickActions)
  const set = usePrefs((s) => s.set)
  const actions = useGlobalActions()
  const setPalette = useActions((s) => s.setPalette)
  const run = (id: QuickActionId) => {
    if (id === 'palette') return setPalette(true)
    actions.find((a) => a.id === QUICK_ACTIONS[id].actionId)?.run()
  }
  const all = Object.keys(QUICK_ACTIONS) as QuickActionId[]
  const visible = ids.filter((id) => id !== 'new-review')
  // Nothing configured: no toolbar at all. Users add actions in Preferences.
  if (!visible.length) return null
  return (
    <div className="hidden items-center gap-1 xl:flex" role="toolbar" aria-label="Hızlı işlemler" data-tour="quick">
      {visible.map((id) => (
          <Tip key={id} content={QUICK_ACTIONS[id].label}>
            <Button variant="ghost" size="sm" icon={QUICK_ACTIONS[id].icon} onClick={() => run(id)} aria-label={QUICK_ACTIONS[id].label} className="px-2.5">
              <span className="hidden 2xl:inline">{QUICK_ACTIONS[id].label}</span>
            </Button>
          </Tip>
        ))}
      <Menu>
        <Tip content="Hızlı işlem çubuğunu düzenle">
          <MenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label="Hızlı işlemleri düzenle">
              <Settings2 />
            </Button>
          </MenuTrigger>
        </Tip>
        <MenuContent>
          <MenuLabel>Çubukta gösterilecekler</MenuLabel>
          {all
            .filter((id) => id !== 'new-review')
            .map((id) => (
              <MenuCheck
                key={id}
                checked={ids.includes(id)}
                onChange={(v) => set({ quickActions: v ? [...ids, id] : ids.filter((x) => x !== id) })}
              >
                {QUICK_ACTIONS[id].label}
              </MenuCheck>
            ))}
          <MenuSep />
          <MenuItem icon={<ArrowUpDown />} onSelect={() => set({ quickActions: ['new-review'] })}>
            Varsayılana dön
          </MenuItem>
        </MenuContent>
      </Menu>
    </div>
  )
}

function ModeSwitch() {
  const mode = usePrefs((s) => s.mode)
  const set = usePrefs((s) => s.set)
  const pathname = normalizePath(useLocation().pathname)
  const nav = useNavigate()
  const pick = (next: 'user' | 'admin') => {
    if (next === mode) return
    set({ mode: next })
    if (next === 'user' && isAdminOnly(pathname)) nav('/basla')
  }
  const btn = (active: boolean) =>
    cn(
      'h-7 shrink-0 whitespace-nowrap rounded px-1.5 text-xs transition-colors sm:px-2',
      active ? 'bg-brass-soft font-semibold text-ink' : 'text-muted hover:text-ink',
    )
  return (
    <div
      role="group"
      aria-label="Görünüm modu"
      className="inline-flex shrink-0 items-center gap-0.5 rounded-md border border-line bg-surface p-0.5"
    >
      <button type="button" aria-pressed={mode === 'user'} onClick={() => pick('user')} className={btn(mode === 'user')}>
        <span className="sm:hidden" aria-hidden>Kul.</span>
        <span className="sr-only sm:not-sr-only">Kullanıcı</span>
      </button>
      <button type="button" aria-pressed={mode === 'admin'} onClick={() => pick('admin')} className={btn(mode === 'admin')}>
        <span className="sm:hidden" aria-hidden>Yön.</span>
        <span className="sr-only sm:not-sr-only">Yönetici</span>
      </button>
    </div>
  )
}

export function Topbar() {
  const pathname = normalizePath(useLocation().pathname)
  const mode = usePrefs((s) => s.mode)
  const nav = useNavigate()
  const setPalette = useActions((s) => s.setPalette)
  const [mobile, setMobile] = useState(false)
  const title = pageTitle(pathname)
  return (
    <header
      data-no-print
      className="sticky top-0 z-40 border-b border-line bg-bg/80 backdrop-blur-xl supports-[backdrop-filter]:bg-bg/70"
    >
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Menüyü aç" onClick={() => setMobile(true)}>
          <MenuIcon />
        </Button>
        <nav aria-label="Konum" className="hidden min-w-0 flex-1 items-center gap-1.5 whitespace-nowrap text-sm md:flex">
          {pathname !== '/' && pathname !== '/arastirma' && (
            <>
              {routeMode(pathname) === 'research' ? (
                <Link to="/arastirma" className="hidden shrink-0 text-muted hover:text-ink 2xl:inline">Araştırma</Link>
              ) : (
                <Link to={mode === 'user' ? '/basla' : '/'} className="hidden shrink-0 text-muted hover:text-ink 2xl:inline">Cerno</Link>
              )}
              <ChevronRight className="hidden size-3.5 shrink-0 text-line-strong 2xl:block" aria-hidden />
            </>
          )}
          {pathname.startsWith('/dosyalar/') && (
            <>
              <Link to="/dosyalar" className="hidden shrink-0 text-muted hover:text-ink 2xl:inline">Kayıtlı dosyalar</Link>
              <ChevronRight className="hidden size-3.5 shrink-0 text-line-strong 2xl:block" aria-hidden />
            </>
          )}
          <span className="min-w-0 truncate font-semibold text-ink" aria-current="page">{title}</span>
        </nav>
        <span className="min-w-0 flex-1 truncate font-semibold md:hidden">{title}</span>

        <div className="ml-auto flex shrink-0 items-center gap-1.5">
          <ModeSwitch />
          <button
            type="button"
            onClick={() => setPalette(true)}
            data-tour="search"
            className="group hidden h-9 w-56 items-center gap-2 rounded-md border border-line bg-surface px-3 text-sm text-muted transition-colors hover:border-line-strong hover:text-ink-2 xl:flex 2xl:w-72"
          >
            <Search className="size-4" />
            <span className="flex-1 text-left">Ara veya komut çalıştır…</span>
            <Kbd>{MOD}</Kbd>
            <Kbd>K</Kbd>
          </button>
          <Button variant="ghost" size="icon" className="xl:hidden" aria-label="Ara" onClick={() => setPalette(true)}>
            <Search />
          </Button>
          <QuickBar />
          <Menu>
            <MenuTrigger asChild>
              <Button variant="primary" size="sm" icon={<Plus />} className="hidden sm:inline-flex" data-tour="new">
                Yeni
              </Button>
            </MenuTrigger>
            <MenuContent>
              <MenuLabel>Yeni inceleme</MenuLabel>
              {MODULE_LIST.map((m) => {
                const Icon = MODULE_ICON[m.key]
                return (
                  <MenuItem key={m.key} icon={<Icon />} onSelect={() => nav(`${m.route}?new=1`)}>
                    {m.title}
                  </MenuItem>
                )
              })}
              <MenuSep />
              <MenuItem onSelect={() => nav('/satin-alma-inceleme?example=line_signals')}>Örnekle dene</MenuItem>
            </MenuContent>
          </Menu>
          <div className="mx-1 hidden h-6 w-px bg-line sm:block" aria-hidden />
          <UnsavedIndicator />
          <BackupReminder />
          <span data-tour="model" className="inline-flex"><ModelBadge /></span>
          <ThemeMenu />
        </div>
      </div>
      <Sheet open={mobile} onOpenChange={setMobile} side="left" width="max-w-xs" title={<span className="flex items-center gap-2"><BrandMark className="size-7" /> Cerno</span>}>
        <div className={cn('-mx-6 -my-5 min-h-full bg-shell px-3 py-5 text-shell-ink')}>
          <SidebarNav onNavigate={() => setMobile(false)} />
        </div>
      </Sheet>
    </header>
  )
}
