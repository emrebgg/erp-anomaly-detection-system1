import { BadgeCheck, ChevronDown, Database, FileChartColumn, FolderOpen, LayoutDashboard, ListOrdered, Moon, ScanSearch, Scale, SearchCheck, ShieldCheck, ShoppingCart, Sun, UserRound, FlaskConical, FileSearch, type LucideIcon } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import { cn } from '@/lib/utils'

type NavItem = { to: string; name: string; icon: LucideIcon; end?: boolean }

const PRIMARY_NAVIGATION: NavItem[] = [
  { to: '/', name: 'Sonuçlar', icon: LayoutDashboard, end: true },
  { to: '/synb2b-inceleme', name: 'İşlem inceleme', icon: SearchCheck },
  { to: '/fatura-denemesi', name: 'Fatura denemesi', icon: FileSearch },
]

const OTHER_NAVIGATION: NavItem[] = [
  { to: '/satis-denetimi', name: 'Etiketli satış denetimi', icon: ShoppingCart },
  { to: '/karsilastirmalar', name: 'Veri karşılaştırmaları', icon: FlaskConical },
  { to: '/arastirma/genel-bakis', name: 'Genel bakış', icon: LayoutDashboard, end: true },
  { to: '/islemler', name: 'İşlemler', icon: ListOrdered },
  { to: '/gercek-veri', name: 'Gerçek veri', icon: Database },
  { to: '/gercek-satis', name: 'Gerçek satış', icon: ShoppingCart },
  { to: '/satis-faturalari', name: 'Satış faturaları', icon: FileSearch },
  { to: '/etiketli-faturalar', name: 'Etiketli faturalar', icon: FlaskConical },
  { to: '/uzman-incelemesi', name: 'Uzman doğrulaması', icon: BadgeCheck },
  { to: '/inceleme', name: 'İnceleme', icon: SearchCheck },
  { to: '/mevzuat', name: 'Mevzuat', icon: Scale },
  { to: '/raporlar', name: 'Raporlar', icon: FileChartColumn },
  { to: '/kapsam', name: 'Anomali kapsamı', icon: ScanSearch },
  { to: '/etiketli-erp', name: 'Etiketli SAP deneyi', icon: FlaskConical },
  { to: '/etiketli-erpsim', name: 'Etiketli ERPsim', icon: FileSearch },
  { to: '/hoca-demo', name: 'Toplantı demosu', icon: FileChartColumn },
  { to: '/grup-dogrulama', name: 'Grup doğrulaması', icon: FlaskConical },
  { to: '/kart-odemeleri', name: 'Gerçek kart testi', icon: FlaskConical },
  { to: '/ieee-cis', name: 'IEEE · yüksek recall', icon: FlaskConical },
]

const NAV_ITEM_CLASS =
  'flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground'

function ReviewerDialog() {
  const { reviewer, setReviewer } = useApp()
  const [draft, setDraft] = useState(reviewer)
  return (
    <Dialog onOpenChange={(open) => open && setDraft(reviewer)}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm">
          <UserRound />
          {reviewer || 'Denetçi adı'}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Denetçi</DialogTitle>
          <DialogDescription>Bu ad, verdiğiniz inceleme kararlarıyla birlikte kaydedilir. Giriş ve yetkilendirme bu sürümde yoktur.</DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-2">
          <Label htmlFor="reviewer">Ad</Label>
          <Input id="reviewer" value={draft} maxLength={120} onChange={(event) => setDraft(event.target.value)} placeholder="Örn. A. Yılmaz" />
        </div>
        <DialogFooter>
          <DialogClose asChild>
            <Button onClick={() => setReviewer(draft.trim())}>Kaydet</Button>
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function AppShell() {
  const { meta, dataset, setDataset, theme, toggleTheme } = useApp()
  const location = useLocation()
  const { data: deploymentMode } = useApi<{ review_only: boolean }>('/api/expert-review/mode')
  const reviewOnly = deploymentMode?.review_only === true

  const isArchivePage = OTHER_NAVIGATION.some((item) =>
    item.end ? location.pathname === item.to : location.pathname === item.to || location.pathname.startsWith(`${item.to}/`),
  )
  const [disclosure, setDisclosure] = useState({ path: location.pathname, open: isArchivePage })
  const othersOpen = disclosure.path === location.pathname ? disclosure.open : isArchivePage

  const isPrimaryRoute =
    location.pathname === '/' || location.pathname.startsWith('/synb2b-inceleme') || location.pathname.startsWith('/fatura-denemesi')

  const primaryItems = reviewOnly ? OTHER_NAVIGATION.filter((item) => item.to === '/uzman-incelemesi') : PRIMARY_NAVIGATION
  const otherItems = reviewOnly ? [] : OTHER_NAVIGATION

  if (reviewOnly && location.pathname !== '/uzman-incelemesi') {
    return <Navigate to="/uzman-incelemesi" replace />
  }
  const isRealDataPage = location.pathname.startsWith('/satis-denetimi') || location.pathname.startsWith('/karsilastirmalar') || location.pathname.startsWith('/gercek-veri') || location.pathname.startsWith('/gercek-satis') || location.pathname.startsWith('/satis-faturalari') || location.pathname.startsWith('/etiketli-faturalar') || location.pathname.startsWith('/uzman-incelemesi') || location.pathname.startsWith('/etiketli-erp') || location.pathname.startsWith('/hoca-demo') || location.pathname.startsWith('/grup-dogrulama') || location.pathname.startsWith('/kart-odemeleri') || location.pathname.startsWith('/ieee-cis')
  return (
    <div className="grid min-h-svh grid-cols-1 md:grid-cols-[14.5rem_1fr]">
      <aside className="flex flex-col gap-1 border-b bg-sidebar p-3 md:sticky md:top-0 md:h-svh md:overflow-y-auto md:border-r md:border-b-0">
        <div className="flex items-center gap-2.5 px-2 py-2">
          <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <ShieldCheck className="size-4.5" aria-hidden />
          </span>
          <span className="flex flex-col leading-tight">
            <span className="font-semibold tracking-tight">ERP RegTech</span>
            <span className="text-xs text-muted-foreground">System 1 · İşlem inceleme</span>
          </span>
        </div>
        <nav className="mt-2 flex flex-wrap items-center gap-1 md:flex-col md:items-stretch" aria-label="Ana menü">
          {primaryItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setDisclosure({ path: item.to, open: false })}
              className={({ isActive }) => cn(NAV_ITEM_CLASS, 'whitespace-nowrap', isActive && 'bg-muted text-foreground')}
            >
              <item.icon className="size-4" aria-hidden />
              {item.name}
            </NavLink>
          ))}
          {otherItems.length > 0 && (
            <div className="flex w-full flex-col gap-1">
              <button
                type="button"
                onClick={() => setDisclosure({ path: location.pathname, open: !othersOpen })}
                aria-expanded={othersOpen}
                aria-controls="diger-calismalar"
                className={cn(NAV_ITEM_CLASS, 'justify-between gap-3 whitespace-nowrap', othersOpen && 'text-foreground')}
              >
                <span className="flex items-center gap-2.5">
                  <FolderOpen className="size-4" aria-hidden />
                  Diğer çalışmalar
                </span>
                <ChevronDown className={cn('size-4 shrink-0 transition-transform', othersOpen && 'rotate-180')} aria-hidden />
              </button>
              {othersOpen && (
                <div id="diger-calismalar" className="flex flex-wrap gap-1 border-l pl-2 md:flex-col">
                  {otherItems.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) => cn(NAV_ITEM_CLASS, 'min-w-0', isActive && 'bg-muted text-foreground')}
                    >
                      <item.icon className="size-4 shrink-0" aria-hidden />
                      {item.name}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          )}
        </nav>
        <p className="mt-auto hidden px-2 pb-1 text-xs leading-relaxed text-muted-foreground md:block">
          Gerçek ve sentetik veri analizleri ayrıdır. Skorlar doğrulanmış hile veya hukuki ihlal kanıtı değildir.
        </p>
      </aside>
      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-10 flex flex-wrap items-center justify-end gap-2 border-b bg-background/85 px-4 py-2.5 backdrop-blur md:px-6">
          {meta && !isRealDataPage && !isPrimaryRoute && (
            <Select value={dataset} onValueChange={setDataset}>
              <SelectTrigger size="sm" className="max-w-72" aria-label="Veri kümesi">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {meta.datasets.map((item) => (
                  <SelectItem key={item.key} value={item.key}>
                    {item.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          {!isPrimaryRoute && <ReviewerDialog />}
          <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Açık temaya geç' : 'Koyu temaya geç'}>
            {theme === 'dark' ? <Sun /> : <Moon />}
          </Button>
        </header>
        <main className="mx-auto flex w-full max-w-[90rem] flex-col gap-5 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export function PageHeader({ title, description, children }: { title: string; description?: ReactNode; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="flex min-w-0 flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="max-w-3xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  )
}
