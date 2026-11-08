import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigationType } from 'react-router-dom'
import { ArrowUpRight, BookOpen, Building2, ChevronRight, CircleHelp, ClipboardCheck, FileSearch, FolderOpen, HandCoins, Home, Landmark, Menu, Moon, PanelLeftClose, Scale, ShieldCheck, Sun, WalletCards, X, type LucideIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { useApp } from '@/context/app-state'
import { THESIS_TITLE } from '@/lib/thesis'

type NavigationItem = { to: string; text: string; Icon: LucideIcon }
const groups: { label: string; items: NavigationItem[] }[] = [
  { label: 'Çalışma alanı', items: [
    { to: '/', text: 'Başlangıç', Icon: Home },
    { to: '/dosyalar', text: 'Kayıtlı dosyalar', Icon: FolderOpen },
  ] },
  { label: 'İncelemeler', items: [
    { to: '/satin-alma-inceleme', text: 'İnceleme', Icon: FileSearch },
    { to: '/ihale-inceleme', text: 'İhale süreci', Icon: Landmark },
    { to: '/sozlesme-inceleme', text: 'Sözleşme uygulaması', Icon: HandCoins },
    { to: '/odeme-mutabakat', text: 'Banka / ERP mutabakatı', Icon: WalletCards },
    { to: '/yillik-alim-siniri', text: 'Yıllık alım sınırı', Icon: Building2 },
  ] },
  { label: 'Kaynaklar ve destek', items: [
    { to: '/degerlendirme', text: 'İnsan değerlendirmesi', Icon: ClipboardCheck },
    { to: '/mevzuat', text: 'Mevzuat kaynakları', Icon: Scale },
    { to: '/yardim', text: 'Yardım ve yedek', Icon: CircleHelp },
  ] },
]

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  return <nav aria-label="Ana menü" className="workspace-navigation">
    {groups.map(group => <div className="workspace-nav-group" key={group.label}>
      <p className="workspace-nav-label">{group.label}</p>
      {group.items.map(({ to, text, Icon }) => <NavLink key={to} to={to} end={to === '/'} onClick={onNavigate} className={({ isActive }) => `workspace-nav-link${isActive ? ' is-active' : ''}`}>
        <Icon size={18} strokeWidth={1.7} aria-hidden="true" /><span>{text}</span><ChevronRight className="workspace-nav-arrow" size={14} aria-hidden="true" />
      </NavLink>)}
    </div>)}
  </nav>
}

function Brand({ onNavigate }: { onNavigate?: () => void }) {
  return <Link to="/" className="workspace-brand" onClick={onNavigate} aria-label="Satın alma incelemesi ana sayfa">
    <span className="workspace-brand-mark"><FileSearch size={23} strokeWidth={1.6} aria-hidden="true" /></span>
    <span><strong>İnceleme masası<span className="workspace-brand-dot">.</span></strong><small>Satın alma ve mevzuat</small></span>
  </Link>
}

export function LocalShell() {
  const { theme, toggleTheme } = useApp()
  const { pathname } = useLocation()
  const navigationType = useNavigationType()
  const [menuOpen, setMenuOpen] = useState(false)
  const main = useRef<HTMLElement>(null)
  const previousPath = useRef(pathname)
  const menuNavigation = useRef(false)
  const current = groups.flatMap(group => group.items).find(item => item.to === '/' ? pathname === '/' : pathname === item.to || pathname.startsWith(item.to + '/'))

  useEffect(() => {
    document.title = `${current?.text ?? 'İnceleme'} · ${THESIS_TITLE}`
    if (previousPath.current !== pathname) {
      main.current?.focus({ preventScroll: true })
      if (navigationType !== 'POP') window.scrollTo({ top: 0, behavior: 'instant' })
      previousPath.current = pathname
    }
  }, [pathname, current?.text, navigationType])

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 768px)')
    const closeOnDesktop = () => { if (desktop.matches) { menuNavigation.current = true; setMenuOpen(false) } }
    desktop.addEventListener('change', closeOnDesktop)
    return () => desktop.removeEventListener('change', closeOnDesktop)
  }, [])

  function navigateFromMenu() { menuNavigation.current = true; setMenuOpen(false) }

  return <div className="local-shell workspace-shell">
    <a href="#main-content" className="workspace-skip-link">İçeriğe geç</a>
    <aside className="workspace-sidebar">
      <Brand />
      <Navigation />
      <div className="workspace-sidebar-bottom">
        <Link to="/yardim" className="workspace-support"><BookOpen size={18} aria-hidden="true" /><span>İlk kez mi kullanıyorsunuz?<small>Kullanım ve yedekleme</small></span><ArrowUpRight size={15} aria-hidden="true" /></Link>
        <div className="workspace-private"><ShieldCheck size={15} aria-hidden="true" /><span>Bu bilgisayarda yerel kullanım</span></div>
      </div>
    </aside>
    <div className="workspace-body">
      <header className="workspace-topbar">
        <div className="flex min-w-0 items-center gap-3">
          <Dialog open={menuOpen} onOpenChange={setMenuOpen}>
            <DialogTrigger asChild><Button variant="ghost" size="icon" className="md:hidden" aria-label="Menüyü aç" onClick={() => { menuNavigation.current = false }}><Menu /></Button></DialogTrigger>
            <DialogContent className="workspace-mobile-menu" showCloseButton={false} onCloseAutoFocus={event => { if (menuNavigation.current) { event.preventDefault(); main.current?.focus({ preventScroll: true }); menuNavigation.current = false } }}>
              <DialogTitle className="sr-only">Uygulama menüsü</DialogTitle>
              <DialogDescription className="sr-only">İnceleme türleri, kayıtlı dosyalar ve yardım.</DialogDescription>
              <div className="flex items-center justify-between"><Brand onNavigate={navigateFromMenu} /><DialogClose asChild><Button variant="ghost" size="icon" aria-label="Menüyü kapat"><X /></Button></DialogClose></div>
              <Navigation onNavigate={navigateFromMenu} />
              <p className="workspace-private"><ShieldCheck size={15} aria-hidden="true" />Bu bilgisayarda yerel kullanım</p>
            </DialogContent>
          </Dialog>
          <PanelLeftClose size={18} className="hidden text-muted-foreground md:block" aria-hidden="true" />
          <span className="hidden text-sm text-muted-foreground lg:inline">Çalışma alanı</span><ChevronRight size={14} className="hidden text-muted-foreground lg:block" aria-hidden="true" />
          <span className="truncate text-sm font-medium">{current?.text ?? 'İnceleme dosyası'}</span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
          <span className="workspace-local-tag"><span aria-hidden="true" />Yerel çalışma</span>
          <span className="hidden h-5 border-l sm:block" aria-hidden="true" />
          <Button asChild variant="ghost" size="icon" className="hidden sm:inline-flex"><Link to="/yardim" aria-label="Kullanım yardımını aç"><CircleHelp /></Link></Button>
          <Button variant="ghost" size="icon" aria-label={theme === 'dark' ? 'Açık temaya geç' : 'Koyu temaya geç'} onClick={toggleTheme}>{theme === 'dark' ? <Sun /> : <Moon />}</Button>
        </div>
      </header>
      <main ref={main} id="main-content" tabIndex={-1} className="workspace-main"><Outlet /></main>
      <footer className="workspace-footer"><span>Satın alma inceleme masası</span><span>Belgeye dayalı inceleme · Yerel kayıt</span></footer>
    </div>
  </div>
}
