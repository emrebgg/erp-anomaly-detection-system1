import { Link } from 'react-router'
import { ArrowRight, BookOpen, CheckCircle2, FileSearch, FolderOpen, LifeBuoy, SearchCheck } from 'lucide-react'
import { PageHeader } from '@/components/shell/PageSkeleton'
import { Card, SectionTitle } from '@/components/ui/primitives'

const STEPS = [
  { num: 1, title: 'Kayıtları yükleyin', detail: 'Excel şablonu veya örnek defter' },
  { num: 2, title: 'Taramayı başlatın', detail: 'birkaç saniye sürer' },
  { num: 3, title: 'Uyarıları inceleyin', detail: 'kanıt, mevzuat, not ve rapor' },
]

const CHECKS = [
  { title: 'Mükerrer fatura', detail: 'Aynı belge iki kez kaydedilmiş olabilir.' },
  { title: 'Fazla ödeme', detail: 'Ödenen toplam fatura tutarını aşıyor.' },
  { title: 'Kabulden önce ödeme', detail: 'Ödeme tarihinde kabul kaydı yok.' },
  { title: 'Bölünmüş alım', detail: 'Aynı ihtiyaç 22/d limitinin altında parçalanmış.' },
  { title: '22/d limit aşımı', detail: 'Tutar işlem tarihindeki limiti aşıyor.' },
  { title: 'Eksik 22/d belgesi', detail: 'Onay veya fiyat araştırması yok.' },
  { title: 'Onaydan önce fiyat araştırması', detail: 'Belge sırası ters.' },
]

const QUICK_LINKS = [
  { to: '/dosyalar', label: 'Kayıtlı dosyalar', icon: FolderOpen },
  { to: '/mevzuat', label: 'Mevzuat kaynakları', icon: BookOpen },
  { to: '/yardim', label: 'Yardım', icon: LifeBuoy },
]

export default function StartPage() {
  return (
    <div className="mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 md:px-8 [&>header]:mb-0">
      <PageHeader
        title="Satın alma denetimi"
        lead="Kurumunuzun satın alma kayıtlarını yükleyin; Cerno riskli kayıtları bulur ve her birini kanıtı ve mevzuat dayanağıyla gösterir. Sonuçlar inceleme adayıdır, hukuki karar değildir."
      />

      <section aria-label="Başlangıç seçenekleri" className="grid gap-4 md:grid-cols-2">
        <Link to="/erp-denetimi" className="group block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass">
          <Card interactive className="flex h-full flex-col gap-3 p-6">
            <div className="grid size-11 place-items-center rounded-xl border border-line bg-brass-soft text-brass-strong">
              <FileSearch className="size-5" aria-hidden />
            </div>
            <div className="grid gap-1.5">
              <h2 className="text-lg font-bold text-ink">Bütün defteri denetle</h2>
              <p className="text-sm leading-relaxed text-muted">
                Bir yıllık sipariş, fatura, kabul ve ödeme kayıtlarını tek seferde tarayın. Örnek defterle hemen deneyebilirsiniz.
              </p>
            </div>
            <span className="mt-auto inline-flex items-center gap-1.5 pt-2 text-sm font-semibold text-brass-strong transition-transform group-hover:translate-x-0.5">
              Defter denetimine git <ArrowRight className="size-4" aria-hidden />
            </span>
          </Card>
        </Link>

        <Link to="/satin-alma-inceleme" className="group block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass">
          <Card interactive className="flex h-full flex-col gap-3 p-6">
            <div className="grid size-11 place-items-center rounded-xl border border-line bg-surface-2 text-brass">
              <SearchCheck className="size-5" aria-hidden />
            </div>
            <div className="grid gap-1.5">
              <h2 className="text-lg font-bold text-ink">Tek bir alım dosyasını incele</h2>
              <p className="text-sm leading-relaxed text-muted">
                Bir alımın kayıtlarını adım adım kontrol edin, bulguları kaydedin ve rapor alın.
              </p>
            </div>
            <span className="mt-auto inline-flex items-center gap-1.5 pt-2 text-sm font-semibold text-brass-strong transition-transform group-hover:translate-x-0.5">
              İncelemeye başla <ArrowRight className="size-4" aria-hidden />
            </span>
          </Card>
        </Link>
      </section>

      <section aria-label="Nasıl çalışır?" className="grid gap-3 pt-2">
        <SectionTitle title="Nasıl çalışır?" />
        <ol className="grid gap-4 md:grid-cols-3">
          {STEPS.map((s) => (
            <li key={s.num}>
              <Card className="flex h-full items-start gap-4 p-5">
                <span className="tnum grid size-8 shrink-0 place-items-center rounded-full border border-brass/30 bg-brass-soft text-sm font-bold text-brass-strong">
                  {s.num}
                </span>
                <div className="min-w-0">
                  <p className="font-semibold text-ink">{s.title}</p>
                  <p className="mt-0.5 text-sm text-muted">{s.detail}</p>
                </div>
              </Card>
            </li>
          ))}
        </ol>
      </section>

      <section aria-label="Neleri kontrol eder?" className="grid gap-3 pt-2">
        <SectionTitle title="Neleri kontrol eder?" />
        <Card className="p-5">
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {CHECKS.map((c) => (
              <li key={c.title} className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-brass" aria-hidden />
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-ink">{c.title}</p>
                  <p className="text-sm text-muted">{c.detail}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </section>

      <nav aria-label="Diğer bağlantılar" className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-line pt-4">
        {QUICK_LINKS.map((l) => (
          <Link
            key={l.to}
            to={l.to}
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-2 transition-colors hover:text-brass-strong"
          >
            <l.icon className="size-4 text-muted" aria-hidden />
            {l.label}
          </Link>
        ))}
      </nav>

      <p className="text-xs text-muted">
        Ayrıntılı ölçümler ve araştırma ekranları için sağ üstten Yönetici moduna geçebilirsiniz.
      </p>
    </div>
  )
}
