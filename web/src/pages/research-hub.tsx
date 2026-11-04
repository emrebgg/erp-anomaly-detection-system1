import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'
import { PageHeader } from '@/components/layout/app-shell'
import { ProcurementEvaluation } from '@/components/procurement-evaluation'

const GROUPS = [
  { title: 'Fatura ve ödeme modelleri', items: [['/fatura-odeme', 'Model sonuçları ve kanıt paketleri'], ['/synb2b-inceleme', 'Tek işlem inceleme'], ['/fatura-denemesi', 'Fatura modeli denemesi'], ['/synb2b-sonuclar', 'Önceki işlem sonuçları']] },
  { title: 'Gerçek süreçler ve veri karşılaştırmaları', items: [['/gercek-veri', 'Satın alma olayları · BPI 2019'], ['/karsilastirmalar', 'Veri karşılaştırmaları'], ['/satis-denetimi', 'Satış denetimi'], ['/gercek-satis', 'Gerçek satış görüntüsü'], ['/satis-faturalari', 'Satış faturaları']] },
  { title: 'Deneyler ve doğrulama', items: [['/uzman-incelemesi', 'Uzman doğrulaması'], ['/etiketli-faturalar', 'Etiketli faturalar'], ['/etiketli-erp', 'SAP deneyi'], ['/etiketli-erpsim', 'ERPsim deneyi'], ['/grup-dogrulama', 'Grup doğrulaması'], ['/kart-odemeleri', 'Kart ödemeleri'], ['/ieee-cis', 'IEEE-CIS deneyi']] },
  { title: 'Önceki çalışmalar', items: [['/arastirma/genel-bakis', 'Muhasebe genel bakışı'], ['/islemler', 'Muhasebe işlemleri'], ['/inceleme', 'Fiş inceleme kuyruğu'], ['/raporlar', 'Muhasebe raporları'], ['/kapsam', 'Anomali kapsamı'], ['/hoca-demo', 'Toplantı demosu'], ['/arastirma/mevzuat-plani', 'Önceki mevzuat araştırma planı']] },
]
export function ResearchHubPage() {
  return <div className="mx-auto w-full max-w-5xl space-y-6"><PageHeader title="Araştırma çalışmaları" description="Model deneyleri, geçmiş sonuçlar ve geliştirme değerlendirmeleri." /><div className="grid gap-5 md:grid-cols-2">{GROUPS.map(group => <section key={group.title} className="rounded-xl border bg-card p-5"><h2 className="mb-4 font-semibold">{group.title}</h2><div className="divide-y">{group.items.map(([url, title]) => <Link key={url} to={url} className="flex items-center justify-between gap-3 py-3 text-sm text-muted-foreground hover:text-foreground">{title}<ArrowUpRight className="size-4 shrink-0" aria-hidden /></Link>)}</div></section>)}</div><ProcurementEvaluation /></div>
}
