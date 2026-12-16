import { Link } from 'react-router'
import { ArrowRight, ChevronRight } from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Button } from '@/components/ui/button'
import { Card, Notice } from '@/components/ui/primitives'
import { NAV, type NavItem } from '@/lib/nav'

const research = NAV.find((g) => g.id === 'research')!.items
const byRoute = (to: string) => research.find((n) => n.to === to) as NavItem

/** Screens grouped by the question they answer for the advisor or jury. */
const SECTIONS: { title: string; lead: string; routes: string[] }[] = [
  {
    title: 'Model ne kadar iyi çalışıyor?',
    lead: 'Etiketli kaynaklarda doğru kararlar, yanlış alarmlar ve kaçırılan kayıtlar.',
    routes: ['/model-basarimi', '/veri-kutuphanesi', '/canli-fatura-analizi'],
  },
  {
    title: 'Gerçek veride ne buluyor?',
    lead: 'Özgün olay kayıtları üzerinde tarama; her işaret kaynağındaki olayla açılır.',
    routes: ['/tam-veri-analizi', '/veri-analizi'],
  },
  {
    title: 'Gerekçeler nasıl değerlendiriliyor?',
    lead: 'Saklanan kanıt dosyaları, uzman ve araştırmacı formları, sunum paketi.',
    routes: ['/fatura-dosyalari', '/degerlendirme', '/arastirmaci-kontrolu', '/arastirma-masasi'],
  },
]

/** Suggested order for a 20-minute advisor or jury walkthrough. Sequence matters, so it is numbered. */
const TOUR: { to: string; label: string; note: string }[] = [
  { to: '/model-basarimi', label: 'Model başarımı', note: '7 etiketli kaynakta ölçülen sonuçlar' },
  { to: '/veri-kutuphanesi', label: 'Veri kütüphanesi', note: 'Kaynak seçimi ve canlı analiz' },
  { to: '/tam-veri-analizi', label: 'Tam veri taraması', note: 'BPI 2019 bütün kaynak' },
  { to: '/satin-alma-inceleme?example=line_signals', label: 'Satın alma incelemesi', note: 'Örnek dosyada kural, mevzuat ve gerekçe' },
  { to: '/arastirma-masasi', label: 'Doğrulama ve sunum', note: 'Hatalar, sınırlar ve sunum paketi' },
]

function ScreenRow({ item }: { item: NavItem }) {
  return (
    <li>
      <Link to={item.to} className="group flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-surface-2">
        <item.icon className="size-4 shrink-0 text-muted group-hover:text-brass" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold text-ink">{item.label}</span>
          {item.description && <span className="mt-0.5 block text-xs text-muted">{item.description}</span>}
        </span>
        <ChevronRight className="size-4 shrink-0 text-line-strong transition-colors group-hover:text-brass" aria-hidden />
      </Link>
    </li>
  )
}

export default function ResearchHubPage() {
  return (
    <Page>
      <PageHeader
        title="Araştırma"
        lead="Tezin ölçüm, gösterim ve değerlendirme ekranları. Günlük inceleme işinden ayrı tutulur. Buradaki sayılar model ve veri başarımını gösterir; hukuki karar değildir."
        actions={
          <>
            <Button asChild variant="primary">
              <Link to="/model-basarimi">Model başarımını gör</Link>
            </Button>
            <Button asChild>
              <Link to="/veri-kutuphanesi">Veri setlerini analiz et</Link>
            </Button>
            <Button asChild variant="ghost">
              <Link to="/tam-veri-analizi">Tam veri setini tara</Link>
            </Button>
          </>
        }
      />

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          {SECTIONS.map((s) => (
            <Card key={s.title} className="overflow-hidden">
              <div className="border-b border-line px-5 py-4">
                <h2 className="text-[0.9375rem] font-bold text-ink">{s.title}</h2>
                <p className="mt-0.5 text-sm text-muted">{s.lead}</p>
              </div>
              <ul className="divide-y divide-line">
                {s.routes.map((r) => (
                  <ScreenRow key={r} item={byRoute(r)} />
                ))}
              </ul>
            </Card>
          ))}
        </div>

        <aside className="space-y-6 xl:sticky xl:top-24" aria-label="Sunum rehberi">
          <Card>
            <div className="border-b border-line px-5 py-4">
              <h2 className="text-[0.9375rem] font-bold text-ink">Sunum için önerilen sıra</h2>
              <p className="mt-0.5 text-sm text-muted">Yaklaşık 20 dakikalık danışman veya jüri gösterimi.</p>
            </div>
            <ol className="px-5 py-3">
              {TOUR.map((t, i) => (
                <li key={t.to}>
                  <Link to={t.to} className="group -mx-2 flex items-start gap-3 rounded-md px-2 py-2.5 hover:bg-surface-2">
                    <span className="tnum mt-px grid size-6 shrink-0 place-items-center rounded-full border border-line-strong text-xs font-semibold text-ink-2 group-hover:border-brass group-hover:text-brass">
                      {i + 1}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-ink">{t.label}</span>
                      <span className="block text-xs text-muted">{t.note}</span>
                    </span>
                    <ArrowRight className="mt-1 size-3.5 shrink-0 text-line-strong group-hover:text-brass" aria-hidden />
                  </Link>
                </li>
              ))}
            </ol>
          </Card>
          <Notice tone="neutral" title="Açık sınırlar">
            Bağımsız hukuk uzmanı değerlendirmesi yapılmadı. Mevzuat derlemi 03.11.2026'ya kadar doğrulandı. Model metninin anlamı ve hukuki yeterliliği otomatik
            olarak doğrulanmış sayılmaz.
          </Notice>
        </aside>
      </div>
    </Page>
  )
}
