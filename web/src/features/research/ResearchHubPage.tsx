import { Link } from 'react-router'
import {
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  Cpu,
  FileCheck2,
  FlaskConical,
  Printer,
  Radar,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, Notice, SectionTitle, Stat } from '@/components/ui/primitives'
import { NAV, type NavItem } from '@/lib/nav'

const research = NAV.find((g) => g.id === 'research')!.items
const byRoute = (to: string) => research.find((n) => n.to === to) as NavItem

const CONTRIBUTIONS: { key: string; icon: LucideIcon; text: string }[] = [
  {
    key: 'a',
    icon: Radar,
    text: 'Gerçek, banka etiketli kart verisinde zamana göre kilitli testle ölçülen sahtecilik tespiti ve canlı akış.',
  },
  {
    key: 'b',
    icon: FileCheck2,
    text: 'Bir yıllık satın alma defterini tarayan, kural adaylarını mevzuat motoruyla teyit eden ERP denetimi (7 anomali türü).',
  },
  {
    key: 'c',
    icon: ShieldCheck,
    text: 'Yerel dil modelinin yazdığı gerekçeleri kanıta göre mekanik olarak denetleyen doğrulama katmanı.',
  },
  {
    key: 'd',
    icon: FlaskConical,
    text: "Ön kayıtlı (koşudan önce git'e yazılan) ölçüm protokolü ve tutmayan denemelerin de raporlanması.",
  },
]

const KEY_RESULTS: { area: string; data: string; result: string; note: string }[] = [
  {
    area: 'Kart sahteciliği',
    data: 'ULB/Worldline, 284.807 gerçek işlem; son %20 (56.962 işlem, 75 sahtecilik) kilitli test',
    result: "Yüksek güvenli uyarılarda kesinlik %93,3, yakalama %74,7; 75 sahteciliğin 58'i yakalandı",
    note: 'İnceleme kuyruğu eşik kuralı test sonrası değişti (açıklandı)',
  },
  {
    area: 'ERP · ödeme türleri',
    data: 'BPI 2019 gerçek SAP logu, 228.903 fatura',
    result:
      "Eklenen 300+300 fazla ödeme ve kabulden önce ödemenin tamamı bulundu, eklemeden yanlış uyarı 0; logun kendi kabulden önce ödeme uyarılarından okunan 86/86'sı gerçek sapma",
    note: 'Okuma Claude ile yapıldı, insan denetçi değil',
  },
  {
    area: 'ERP · mükerrer fatura',
    data: '3 ABD yerel yönetimi gerçek ödeme defteri (~900 bin fatura)',
    result: "Eklenen mükerrerlerin %82–84'ü yakalandı; numara kapısı aşırı uyarıyı %96 azalttı",
    note: 'Defterin kendi uyarılarında isabet düşük (%8–22)',
  },
  {
    area: 'ERP · kural türleri',
    data: 'Sentetik kör test, daha önce üretilmemiş 6 defter',
    result: 'Kesinlik %100, toplam yakalama %93,3',
    note: 'Veri ve etiketler aynı üreteçten; kuralın doğru kodlandığını gösterir',
  },
  {
    area: 'Gerekçe denetimi',
    data: 'Yerel modeller (gemma, qwen), 84 uyarı',
    result: 'Serbest yazımda %1–17, kanıta bağlı + denetimde %96–98 denetimden geçti',
    note: 'Denetim biçim ve kanıt uyumunu ölçer, hukuki yeterliliği değil',
  },
  {
    area: 'Model karşılaştırması',
    data: '7 etiketli kaynak (3 gerçek)',
    result:
      "Her kaynakta seçilen model taban model Isolation Forest'ı geçti; gerçek kaynaklarda F1: kart %85, ihale kartelleri %53, e-ticaret %38",
    note: 'Ortak %80 hedefine hiçbir kaynakta ulaşılamadı',
  },
]

const METHOD_PRINCIPLES: string[] = [
  'Zamana göre ayrım ve kilitli test',
  "Ön kayıt: kural, tohum ve başarı ölçütü koşudan önce git'e yazıldı, sonuçtan sonra ayar yapılmadı",
  '%95 güven aralıkları',
  'Gerçek veri üzerine bilinen anomali ekleme ve doğal uyarılardan rastgele örnek okuma',
  'Tutmayan deneme varsayılan yapılmadı (ör. eşleştirici v3)',
]

const LIMITATIONS: string[] = [
  'Türk kurum verisi kamuya açık değil, kural türleri gerçek kurum verisinde ölçülemedi.',
  'Sentetik defterler ve etiketleri yazarın üretecinden.',
  'Gerçek uyarı örneklerini Claude okudu, insan denetçi değil.',
  'Mükerrer faturada gerçek veride isabet düşük.',
  'Hukuki ve anlamsal doğruluk ölçülmedi.',
  "Mevzuat derlemi 03.11.2026'ya kadar doğrulandı.",
]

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

/** Suggested order for an advisor or jury walkthrough. Sequence matters, so it is numbered. */
const TOUR: { to: string; label: string; note: string }[] = [
  { to: '/', label: 'Anomali analizi', note: 'Gerçek kart verisinde canlı akış ve gerekçe denetimi' },
  { to: '/erp-denetimi', label: 'ERP denetimi', note: 'Defter taraması ve sayfa altındaki özet tablo' },
  {
    to: '/satin-alma-inceleme?example=line_signals',
    label: 'Satın alma incelemesi',
    note: 'Tek dosyada kural, mevzuat ve gerekçe',
  },
  { to: '/mevzuat', label: 'Mevzuat kaynakları', note: 'Tarihli ve bütünlüğü doğrulanmış resmî metinler' },
  { to: '/model-basarimi', label: 'Model başarımı', note: '7 kaynakta model karşılaştırması' },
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
        title="Tez özeti"
        lead="Kamu satın almasında ödeme ve satın alma kayıtlarındaki anomalilerin tespiti; her bulgunun kanıt ve işlem tarihinde geçerli mevzuat dayanağıyla, yerel çalışan ve ölçülebilir bir sistemle gösterilmesi."
        actions={
          <div className="flex flex-wrap items-center gap-2 print:hidden">
            <Button asChild variant="primary">
              <Link to="/model-basarimi">Model başarımını gör</Link>
            </Button>
            <Button variant="secondary" onClick={() => window.print()}>
              <Printer className="size-4" aria-hidden />
              Yazdır
            </Button>
          </div>
        }
      />

      <div className="space-y-8 print:space-y-5">
        <section aria-labelledby="arastirma-sorusu" className="print:break-inside-avoid">
          <Card className="border-l-4 border-l-brass px-6 py-6">
            <h2 id="arastirma-sorusu" className="eyebrow text-brass-strong">
              Araştırma sorusu
            </h2>
            <p className="mt-2.5 max-w-[78ch] text-lg font-medium leading-relaxed text-ink">
              Etiketli gerçek verinin az olduğu kamu satın alması alanında, anomali adaylarını yüksek isabetle bulan, her uyarıyı kanıt ve tarihli mevzuatla açıklayan ve doğruluğu dürüstçe ölçülebilen bir sistem kurulabilir mi?
            </p>
          </Card>
        </section>

        <section aria-labelledby="katkilar" className="space-y-3 print:break-inside-avoid">
          <SectionTitle title={<span id="katkilar">Katkılar</span>} />
          <ol className="grid gap-4 md:grid-cols-2">
            {CONTRIBUTIONS.map((c) => (
              <li key={c.key}>
                <Card className="flex h-full items-start gap-4 p-5">
                  <span className="grid size-8 shrink-0 place-items-center rounded-full border border-brass/30 bg-brass-soft text-xs font-bold text-brass-strong">
                    ({c.key})
                  </span>
                  <div className="min-w-0 flex-1">
                    <c.icon className="mb-1.5 size-4 text-brass" aria-hidden />
                    <p className="text-sm leading-relaxed text-ink-2">{c.text}</p>
                  </div>
                </Card>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="temel-sonuclar" className="space-y-4">
          <Card className="grid grid-cols-2 gap-6 px-6 py-5 lg:grid-cols-4 print:break-inside-avoid">
            <Stat label="Gerçek kart işlemi" value="284.807" hint="ULB/Worldline · son %20 kilitli test" />
            <Stat
              label="Kart yüksek güvenli kesinlik"
              value="%93,3"
              hint="Yakalama %74,7 · 75 sahteciliğin 58'i"
              tone="good"
            />
            <Stat label="BPI 2019 fatura" value="228.903" hint="Gerçek SAP logu · 300+300 eklenen bulundu" />
            <Stat label="Gerekçe denetim geçişi" value="%96–98" hint="Kanıta bağlı · serbest yazımda %1–17" />
          </Card>

          <Card className="overflow-hidden print:break-inside-avoid">
            <CardHeader
              as="h2"
              title={<span id="temel-sonuclar">Temel sonuçlar</span>}
              actions={<Badge tone="neutral">6 ölçüm alanı</Badge>}
            />
            <div className="overflow-x-auto print:overflow-visible" tabIndex={0} role="region" aria-label="Temel sonuçlar">
              <table className="w-full min-w-[46rem] text-left text-sm leading-relaxed">
                <thead className="border-b border-line bg-surface-2/60 text-xs font-semibold text-muted">
                  <tr>
                    <th scope="col" className="w-[16%] px-5 py-3">
                      Alan
                    </th>
                    <th scope="col" className="w-[24%] px-4 py-3">
                      Veri
                    </th>
                    <th scope="col" className="w-[36%] px-4 py-3">
                      Sonuç
                    </th>
                    <th scope="col" className="w-[24%] px-5 py-3">
                      Not
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {KEY_RESULTS.map((row) => (
                    <tr key={row.area} className="align-top">
                      <th scope="row" className="px-5 py-3.5 font-semibold text-ink">
                        {row.area}
                      </th>
                      <td className="tnum px-4 py-3.5 text-ink-2">{row.data}</td>
                      <td className="tnum px-4 py-3.5 text-ink">{row.result}</td>
                      <td className="tnum px-5 py-3.5 text-xs leading-relaxed text-muted">{row.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </section>

        <section aria-labelledby="yontem-ilkeleri" className="print:break-inside-avoid">
          <Card>
            <CardHeader as="h2" title={<span id="yontem-ilkeleri">Yöntem ilkeleri</span>} />
            <ul className="grid gap-3 px-5 py-5 md:grid-cols-2">
              {METHOD_PRINCIPLES.map((item) => (
                <li key={item} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-2">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-brass" aria-hidden />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </Card>
        </section>

        <section aria-label="Sınırlar" className="print:break-inside-avoid">
          <Notice tone="warning" title="Sınırlar" className="px-5 py-4">
            <ul className="mt-1.5 grid list-disc gap-1.5 pl-5 text-sm leading-relaxed text-ink-2 md:grid-cols-2 md:gap-x-8">
              {LIMITATIONS.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </Notice>
        </section>

        <section aria-labelledby="sunum-sirasi" className="print:break-inside-avoid">
          <Card>
            <CardHeader as="h2" title={<span id="sunum-sirasi">Sunum sırası</span>} />
            <ol className="divide-y divide-line px-5 py-2">
              {TOUR.map((t, i) => (
                <li key={t.to}>
                  <Link
                    to={t.to}
                    className="group -mx-2 flex items-start gap-3.5 rounded-md px-2 py-3 transition-colors hover:bg-surface-2"
                  >
                    <span className="tnum mt-px grid size-6 shrink-0 place-items-center rounded-full border border-line-strong text-xs font-semibold text-ink-2 group-hover:border-brass group-hover:text-brass">
                      {i + 1}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-ink">{t.label}</span>
                      <span className="block text-xs text-muted">{t.note}</span>
                    </span>
                    <ArrowRight
                      className="mt-1 size-3.5 shrink-0 text-line-strong transition-colors group-hover:text-brass print:hidden"
                      aria-hidden
                    />
                  </Link>
                </li>
              ))}
            </ol>
          </Card>
        </section>

        <section aria-labelledby="teknik-altyapi" className="print:break-inside-avoid">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-line bg-surface-2/60 px-5 py-3.5 text-sm">
            <span id="teknik-altyapi" className="inline-flex shrink-0 items-center gap-1.5 font-semibold text-ink">
              <Cpu className="size-4 text-brass" aria-hidden />
              Teknik altyapı
            </span>
            <p className="text-ink-2">
              Python · FastAPI · LightGBM / XGBoost / scikit-learn · kendi kural ve mevzuat motoru · Ollama ile yerel dil modeli · React + TypeScript · SQLite · tamamen yerel.
            </p>
          </div>
        </section>

        <section
          aria-labelledby="arastirma-ekranlari"
          className="space-y-5 border-t border-line pt-8 print:break-before-page print:border-t-0 print:pt-0"
        >
          <SectionTitle title={<span id="arastirma-ekranlari">Araştırma ekranları</span>} />
          <div className="grid items-start gap-6 md:grid-cols-2 xl:grid-cols-3">
            {SECTIONS.map((s) => (
              <Card key={s.title} className="overflow-hidden print:break-inside-avoid">
                <div className="border-b border-line px-5 py-4">
                  <h3 className="text-[0.9375rem] font-bold text-ink">{s.title}</h3>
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
        </section>
      </div>
    </Page>
  )
}
