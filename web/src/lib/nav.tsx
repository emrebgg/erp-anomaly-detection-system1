import {
  House,
  Database,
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
  Gauge,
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
      { to: '/veri-kutuphanesi', label: 'Veri kütüphanesi', icon: Database, description: 'Çok kaynak · kapsam matrisi · ML ve kanıt' },
      { to: '/model-basarimi', label: 'Model başarımı', icon: Gauge, description: 'Doğruluk · yakalama · yanlış alarm · kaçırılan kayıtlar' },
      { to: '/canli-fatura-analizi', label: 'Canlı fatura analizi', icon: SearchCheck, description: 'Donmuş model · yeni veri · geçmiş kanıtı' },
      { to: '/arastirma-masasi', label: 'Doğrulama ve sunum', icon: ClipboardCheck, description: 'Hatalar · yeni ağlar · uzman formu · hoca gösterimi' },
      { to: '/veri-analizi', label: 'Veri seti ve bulgular', icon: Database, description: 'Gerçek veri · canlı analiz · olay kanıtı' },
      { to: '/tam-veri-analizi', label: 'Tam veri taraması', icon: SearchCheck, description: 'BPI 2019 · bütün kaynak · ilerleme ve kanıt' },
      { to: '/dosyalar', label: 'Kayıtlı dosyalar', icon: FolderOpen, hotkey: 'g d' },
      { to: '/fatura-dosyalari', label: 'Fatura inceleme dosyaları', icon: FileCheck2, description: 'Saklanan kanıt · yerel model · insan incelemesi · rapor' },
      { to: '/arastirmaci-kontrolu', label: 'Araştırmacı kontrolü', icon: ClipboardCheck, description: '40 sabit örnek · gerçek gerekçe · otomatik tutarlılık' },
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
