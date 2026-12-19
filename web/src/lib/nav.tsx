import {
  Compass,
  House,
  Database,
  FolderOpen,
  SearchCheck,
  Landmark,
  FileCheck2,
  WalletCards,
  HandCoins,
  BookOpen,
  LifeBuoy,
  FlaskConical,
  ScanSearch,
  Workflow,
  Table2,
  FileStack,
  UserCheck,
  ListChecks,
  Presentation,
  SlidersHorizontal,
  Gauge,
  Radar,
  FileSearch,
  type LucideIcon,
} from 'lucide-react'
import type { ModuleKey } from './api/types'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  module?: ModuleKey
  hotkey?: string
  description?: string
  adminOnly?: boolean
}

/**
 * Two modes share one sidebar.
 * - Inspection (default): the auditor's daily work. Always expanded.
 * - Research: thesis evidence for the advisor and jury. A collapsible group whose
 *   header opens the /arastirma overview; it expands on its own on research routes.
 */
export interface NavGroup {
  id: 'home' | 'inspection' | 'research' | 'resources'
  group: string
  items: NavItem[]
  collapsible?: boolean
  hub?: string
  adminOnly?: boolean
}

export const NAV: NavGroup[] = [
  {
    id: 'home',
    group: '',
    items: [
      { to: '/basla', label: 'Başlangıç', icon: Compass, description: 'Ne yapmak istediğinizi seçin' },
      { to: '/', label: 'Anomali analizi', icon: Radar, hotkey: 'g b', description: 'Gerçek kart ödemeleri · kanıt · denetlenmiş gerekçe', adminOnly: true },
      { to: '/erp-denetimi', label: 'ERP denetimi', icon: FileSearch, hotkey: 'g e', description: 'Satın alma defteri · motor teyidi · tarihli mevzuat gerekçesi' },
      { to: '/baslangic', label: 'İnceleme masası', icon: House, description: 'Satın alma dosyaları ve son incelemeler', adminOnly: true },
      { to: '/dosyalar', label: 'Kayıtlı dosyalar', icon: FolderOpen, hotkey: 'g d', description: 'Ara, filtrele, durum ve not takibi' },
    ],
  },
  {
    id: 'inspection',
    group: 'İnceleme',
    items: [
      { to: '/satin-alma-inceleme', label: 'Satın alma', icon: SearchCheck, module: 'procurement', hotkey: 'g i', description: 'Sipariş · fatura · kabul · ödeme' },
      { to: '/ihale-inceleme', label: 'İhale süreci', icon: Landmark, module: 'tender', description: 'Bildirim ve sözleşme aralığı' },
      { to: '/sozlesme-inceleme', label: 'Sözleşme uygulaması', icon: FileCheck2, module: 'contract', description: 'İş artışı ve devir' },
      { to: '/odeme-mutabakat', label: 'Banka / ERP mutabakatı', icon: WalletCards, module: 'payment', description: 'Banka hareketi ve ödeme dağıtımı' },
      { to: '/yillik-alim-siniri', label: 'Yıllık alım sınırı', icon: HandCoins, module: 'budget', description: '21/f · 22/d · Kurul görüşü' },
    ],
  },
  {
    id: 'research',
    group: 'Araştırma',
    collapsible: true,
    hub: '/arastirma',
    adminOnly: true,
    items: [
      { to: '/arastirma', label: 'Tez özeti', icon: FlaskConical, hotkey: 'g a', description: 'Araştırma sorusu, katkılar, sonuçlar ve sınırlar' },
      { to: '/model-basarimi', label: 'Model başarımı', icon: Gauge, description: 'Doğruluk · yakalama · yanlış alarm · kaçırılan kayıtlar' },
      { to: '/veri-kutuphanesi', label: 'Veri kütüphanesi', icon: Database, description: 'Çok kaynak · kapsam matrisi · ML ve kanıt' },
      { to: '/canli-fatura-analizi', label: 'Canlı fatura analizi', icon: ScanSearch, description: 'Donmuş model · yeni veri · geçmiş kanıtı' },
      { to: '/tam-veri-analizi', label: 'Tam veri taraması', icon: Workflow, description: 'BPI 2019 · bütün kaynak · ilerleme ve kanıt' },
      { to: '/veri-analizi', label: 'Veri seti ve bulgular', icon: Table2, description: 'Gerçek veri · hızlı analiz · olay kanıtı' },
      { to: '/fatura-dosyalari', label: 'Fatura inceleme dosyaları', icon: FileStack, description: 'Saklanan kanıt · yerel model · insan incelemesi · rapor' },
      { to: '/degerlendirme', label: 'İnsan değerlendirmesi', icon: UserCheck, description: 'Uzman puanlama formu ve iki görüş karşılaştırması' },
      { to: '/arastirmaci-kontrolu', label: 'Araştırmacı kontrolü', icon: ListChecks, description: '40 sabit örnek · gerçek gerekçe · otomatik tutarlılık' },
      { to: '/arastirma-masasi', label: 'Doğrulama ve sunum', icon: Presentation, description: 'Hatalar · yeni ağlar · uzman formu · sunum' },
    ],
  },
  {
    id: 'resources',
    group: 'Kaynaklar',
    items: [
      { to: '/mevzuat', label: 'Mevzuat kaynakları', icon: BookOpen, hotkey: 'g m' },
      { to: '/yardim', label: 'Yardım ve yedek', icon: LifeBuoy, hotkey: 'g y' },
      { to: '/tercihler', label: 'Tercihler', icon: SlidersHorizontal, hotkey: 'g t' },
    ],
  },
]

const RESEARCH_EXTRA = ['/degerlendirme/karsilastir']

/** Drops a trailing slash so '/model-basarimi/' and '/model-basarimi' resolve alike. */
export function normalizePath(pathname: string) {
  return pathname.length > 1 ? pathname.replace(/\/+$/, '') || '/' : pathname
}

/** Which mode a route belongs to. Drives the breadcrumb root and sidebar expansion. */
export function routeMode(rawPath: string): 'research' | 'inspection' {
  const pathname = normalizePath(rawPath)
  const research = NAV.find((g) => g.id === 'research')!
  const hit = research.items.some((n) => n.to === pathname) || RESEARCH_EXTRA.includes(pathname)
  return hit ? 'research' : 'inspection'
}

/** Navigation groups visible in the given app view mode. */
export function navFor(mode: 'user' | 'admin'): NavGroup[] {
  if (mode === 'admin') return NAV
  return NAV.filter((g) => !g.adminOnly).map((g) => ({
    ...g,
    items: g.items.filter((it) => !it.adminOnly),
  }))
}

/** True when a route is hidden behind admin mode. */
export function isAdminOnly(rawPath: string): boolean {
  const pathname = normalizePath(rawPath)
  if (RESEARCH_EXTRA.includes(pathname)) return true
  for (const g of NAV) {
    for (const it of g.items) {
      if (it.to === pathname) return !!(g.adminOnly || it.adminOnly)
    }
  }
  return false
}

export const ALL_NAV = NAV.flatMap((g) => g.items)

export const MODULE_ICON: Record<ModuleKey, LucideIcon> = {
  procurement: SearchCheck,
  tender: Landmark,
  contract: FileCheck2,
  payment: WalletCards,
  budget: HandCoins,
}

export function pageTitle(rawPath: string) {
  const pathname = normalizePath(rawPath)
  if (pathname.startsWith('/dosyalar/')) return 'Kayıt ayrıntısı'
  if (pathname === '/degerlendirme/karsilastir') return 'İki görüşü karşılaştır'
  if (pathname === '/satin-alma-inceleme') return 'Satın alma incelemesi'
  return ALL_NAV.find((n) => n.to === pathname)?.label ?? 'Cerno'
}
