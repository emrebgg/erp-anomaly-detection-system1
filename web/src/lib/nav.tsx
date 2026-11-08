import {
  House,
  FolderOpen,
  SearchCheck,
  Landmark,
  FileCheck2,
  WalletCards,
  HandCoins,
  ClipboardCheck,
  BookOpen,
  LifeBuoy,
  SlidersHorizontal,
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
}

export const NAV: { group: string; items: NavItem[] }[] = [
  {
    group: 'Çalışma alanı',
    items: [
      { to: '/', label: 'Başlangıç', icon: House, hotkey: 'g b' },
      { to: '/dosyalar', label: 'Kayıtlı dosyalar', icon: FolderOpen, hotkey: 'g d' },
    ],
  },
  {
    group: 'İncelemeler',
    items: [
      { to: '/satin-alma-inceleme', label: 'İnceleme', icon: SearchCheck, module: 'procurement', hotkey: 'g i', description: 'Sipariş · fatura · kabul · ödeme' },
      { to: '/ihale-inceleme', label: 'İhale süreci', icon: Landmark, module: 'tender', description: 'Bildirim ve sözleşme aralığı' },
      { to: '/sozlesme-inceleme', label: 'Sözleşme uygulaması', icon: FileCheck2, module: 'contract', description: 'İş artışı ve devir' },
      { to: '/odeme-mutabakat', label: 'Banka / ERP mutabakatı', icon: WalletCards, module: 'payment', description: 'Banka hareketi ve ödeme dağıtımı' },
      { to: '/yillik-alim-siniri', label: 'Yıllık alım sınırı', icon: HandCoins, module: 'budget', description: '21/f · 22/d · Kurul görüşü' },
    ],
  },
  {
    group: 'Kaynaklar ve destek',
    items: [
      { to: '/degerlendirme', label: 'İnsan değerlendirmesi', icon: ClipboardCheck },
      { to: '/mevzuat', label: 'Mevzuat kaynakları', icon: BookOpen, hotkey: 'g m' },
      { to: '/yardim', label: 'Yardım ve yedek', icon: LifeBuoy, hotkey: 'g y' },
      { to: '/tercihler', label: 'Tercihler', icon: SlidersHorizontal, hotkey: 'g t' },
    ],
  },
]

export const ALL_NAV = NAV.flatMap((g) => g.items)

export const MODULE_ICON: Record<ModuleKey, LucideIcon> = {
  procurement: SearchCheck,
  tender: Landmark,
  contract: FileCheck2,
  payment: WalletCards,
  budget: HandCoins,
}

export function pageTitle(pathname: string) {
  if (pathname.startsWith('/dosyalar/')) return 'Kayıt ayrıntısı'
  if (pathname === '/degerlendirme/karsilastir') return 'İki görüşü karşılaştır'
  return ALL_NAV.find((n) => n.to === pathname)?.label ?? 'Cerno'
}
