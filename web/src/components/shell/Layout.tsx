import { Suspense, useEffect, useRef } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import { CommandPalette } from './CommandPalette'
import { ShortcutsDialog, ConnectionBanner, MobileFab, WhatsNew } from './Overlays'
import { ExportDialog } from '@/features/export/ExportDialog'
import { useHotkeys } from '@/lib/hotkeys'
import { useActions } from '@/stores/actions'
import { usePrefs, applyPrefs } from '@/stores/prefs'
import { cycleTheme } from '@/lib/globalActions'
import { pageTitle } from '@/lib/nav'
import { anyUnsaved } from '@/stores/workspace'
import { PageSkeleton } from './PageSkeleton'
import { initSync } from '@/lib/sync'
import { Tour } from './Tour'

export function Layout() {
  const nav = useNavigate()
  const { pathname, hash } = useLocation()
  const mainRef = useRef<HTMLElement>(null)
  const { setPalette, setShortcuts, setExportOpen } = useActions()
  const theme = usePrefs((s) => s.theme)
  const density = usePrefs((s) => s.density)
  const fontScale = usePrefs((s) => s.fontScale)
  const reducedMotion = usePrefs((s) => s.reducedMotion)
  const highContrast = usePrefs((s) => s.highContrast)

  useEffect(() => {
    applyPrefs({ theme, density, fontScale, reducedMotion, highContrast })
    if (theme !== 'system') return
    const mq = matchMedia('(prefers-color-scheme: dark)')
    const on = () => applyPrefs({ theme, density, fontScale, reducedMotion, highContrast })
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [theme, density, fontScale, reducedMotion, highContrast])

  useEffect(() => initSync(), [])

  useEffect(() => {
    const start = usePrefs.getState().startPage
    try {
      if (pathname === '/' && start && start !== '/' && !sessionStorage.getItem('masa.started')) nav(start, { replace: true })
      sessionStorage.setItem('masa.started', '1')
    } catch {
    }
  }, [])

  useEffect(() => {
    document.title = `${pageTitle(pathname)} · Cerno`
    if (hash) {
      setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120)
    } else {
      window.scrollTo({ top: 0 })
      mainRef.current?.focus({ preventScroll: true })
    }
  }, [pathname, hash])

  useEffect(() => {
    const onBefore = (e: BeforeUnloadEvent) => {
      if (anyUnsaved()) {
        e.preventDefault()
        e.returnValue = ''
      }
    }
    window.addEventListener('beforeunload', onBefore)
    return () => window.removeEventListener('beforeunload', onBefore)
  }, [])

  useHotkeys({
    'mod+k': () => setPalette(!useActions.getState().palette),
    'shift+?': () => setShortcuts(true),
    'mod+b': () => usePrefs.getState().set({ sidebarCollapsed: !usePrefs.getState().sidebarCollapsed }),
    'mod+shift+l': cycleTheme,
    'mod+e': () => {
      if (useActions.getState().exportTarget) setExportOpen(true)
    },
    'mod+shift+p': () => window.print(),
    'g b': () => nav('/'),
    'g e': () => nav('/erp-denetimi'),
    'g i': () => nav('/satin-alma-inceleme'),
    'g d': () => nav('/dosyalar'),
    'g a': () => nav('/arastirma'),
    'g m': () => nav('/mevzuat'),
    'g y': () => nav('/yardim'),
    'g t': () => nav('/tercihler'),
  })

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only rounded-md bg-brass px-4 py-2 text-sm font-semibold text-brass-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-[70]"
      >
        İçeriğe geç
      </a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <ConnectionBanner />
        <Topbar />
        <main id="main" ref={mainRef} tabIndex={-1} className="min-w-0 flex-1 outline-none">
          <Suspense fallback={<PageSkeleton />}>
            <Outlet />
          </Suspense>
        </main>
        <footer data-no-print className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-4 text-xs text-muted sm:px-8">
          <span>Cerno · Belgeye dayalı inceleme · Yerel kayıt</span>
          <span>Sonuçlar inceleme adayıdır; hukuki karar değildir.</span>
        </footer>
      </div>
      <CommandPalette />
      <ShortcutsDialog />
      <ExportDialog />
      <WhatsNew />
      <MobileFab />
      <Tour />
    </div>
  )
}
