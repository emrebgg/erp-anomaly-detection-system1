import { Link, useNavigate } from 'react-router'
import { ArrowRight, Sparkles, Upload, FileSpreadsheet, FolderOpen, ArrowUpRight, BookOpen, RotateCw, FileText, Check, History, FlaskConical, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, Disclaimer, EmptyState, Notice, Skeleton } from '@/components/ui/primitives'
import { useCases, useHealth } from '@/lib/queries'
import { MODULE_LIST } from '@/lib/modules'
import { MODULE_ICON } from '@/lib/nav'
import { caseStatus, caseStatusOrder, caseStatusTone } from '@/lib/labels'
import { fmt } from '@/lib/format'
import { endpoints } from '@/lib/api/endpoints'
import { downloadUrl } from '@/lib/download'
import { downloadBackup } from '@/lib/globalActions'
import { useWorkspace, hasUnsaved } from '@/stores/workspace'
import { usePrefs } from '@/stores/prefs'
import { cn } from '@/lib/cn'
import type { CaseMeta } from '@/lib/api/types'

function greeting() {
  const h = new Date().getHours()
  return h < 6 ? 'İyi geceler' : h < 12 ? 'Günaydın' : h < 18 ? 'İyi günler' : 'İyi akşamlar'
}

/** Status counts as a single quiet row of filters above the recent list. */
function StatusStrip() {
  const q = useCases({ limit: 1 })
  const counts = q.data?.counts
  if (!counts) return null
  return (
    <div className="grid grid-cols-2 border-b border-line sm:grid-cols-4">
      {caseStatusOrder.map((s, i) => (
        <Link
          key={s}
          to={`/dosyalar?status=${s}`}
          className={cn('group px-5 py-3 transition-colors hover:bg-surface-2', i > 0 && 'sm:border-l sm:border-line')}
        >
          <span className="block text-xs text-muted">{caseStatus[s]}</span>
          <span className="tnum mt-0.5 block text-lg font-bold text-ink group-hover:text-brass">{counts[s] ?? 0}</span>
        </Link>
      ))}
    </div>
  )
}

function RecentCases() {
  const q = useCases({ limit: 6 })
  return (
    <Card>
      <CardHeader
        as="h2"
        title="Son incelemeler"
        actions={
          <Button asChild variant="ghost" size="sm">
            <Link to="/dosyalar">
              Tümü <ArrowRight />
            </Link>
          </Button>
        }
      />
      <StatusStrip />
      {q.isLoading ? (
        <div className="space-y-3 p-5">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}
        </div>
      ) : !q.data?.items.length ? (
        <EmptyState
          icon={<FolderOpen />}
          title="Henüz kayıtlı inceleme yok"
          description="Bir incelemeyi adıyla kaydettiğinizde burada listelenir; durumunu ve notlarını buradan takip edersiniz."
        />
      ) : (
        <ul className="divide-y divide-line">
          {q.data.items.map((c: CaseMeta) => (
            <li key={c.id}>
              <Link to={`/dosyalar/${c.id}`} className="group flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-surface-2/60">
                <FileText className="size-4 shrink-0 text-muted group-hover:text-brass" aria-hidden />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-ink">{c.title}</span>
                  <span className="block truncate text-xs text-muted">
                    {fmt.relative(c.updated_at)} · {c.actor}
                    {c.notes && ` · ${c.notes.slice(0, 80)}`}
                  </span>
                </span>
                <Badge tone={caseStatusTone[c.status]} dot>
                  {caseStatus[c.status]}
                </Badge>
                <ArrowUpRight className="size-4 text-line-strong transition-colors group-hover:text-brass" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function FirstSteps() {
  const tourDone = usePrefs((s) => s.tourDone)
  const lastBackup = usePrefs((s) => s.lastBackupAt)
  const cases = useCases({ limit: 1 })
  const steps = [
    { done: false, label: 'Boş Excel şablonunu indirin', detail: 'Sipariş, fatura, ödeme ve kabul sayfalarını doldurun; kimlikleri ve bağlantıları koruyun.', action: () => downloadUrl(endpoints.templateUrl('blank')), cta: 'Şablonu indir' },
    { done: (cases.data?.total ?? 0) > 0, label: 'İlk incelemenizi kaydedin', detail: 'Dosyanızı yükleyin, incelemeyi başlatın ve sonucu bir adla kaydedin.', link: '/satin-alma-inceleme?upload=1', cta: 'Dosya yükle' },
    { done: !!lastBackup, label: 'Düzenli yedek alın', detail: 'Yedek dosyası kayıtları, notları ve geçmişi içerir.', action: downloadBackup, cta: 'Yedek indir' },
  ]
  if (tourDone && steps.every((s) => s.done)) return null
  return (
    <Card>
      <CardHeader as="h2" title="İlk incelemeniz için" description="Üç adımda kendi kayıtlarınızla çalışmaya başlayın." />
      <ol className="divide-y divide-line">
        {steps.map((s, i) => (
          <li key={s.label} className="flex items-start gap-4 px-5 py-4">
            <span
              className={cn(
                'tnum grid size-7 shrink-0 place-items-center rounded-full border text-xs font-bold',
                s.done ? 'border-good/30 bg-good-soft text-good' : 'border-line-strong text-ink-2',
              )}
            >
              {s.done ? <><Check className="size-3.5" aria-hidden /><span className="sr-only">Tamamlandı:</span></> : i + 1}
            </span>
            <span className="min-w-0 flex-1">
              <span className={cn('block text-sm font-semibold', s.done ? 'text-muted line-through' : 'text-ink')}>{s.label}</span>
              <span className="mt-0.5 block text-xs text-muted">{s.detail}</span>
            </span>
            {!s.done &&
              (s.link ? (
                <Button asChild size="sm" variant="ghost">
                  <Link to={s.link}>{s.cta}</Link>
                </Button>
              ) : (
                <Button size="sm" variant="ghost" onClick={s.action}>
                  {s.cta}
                </Button>
              ))}
          </li>
        ))}
      </ol>
    </Card>
  )
}

function ModuleList() {
  const modules = useWorkspace((s) => s.modules)
  return (
    <Card className="overflow-hidden">
      <CardHeader as="h2" title="İnceleme türleri" description="Sürecin hangi aşamasını incelemek istiyorsunuz?" />
      <ul className="divide-y divide-line">
        {MODULE_LIST.map((m) => {
          const Icon = MODULE_ICON[m.key]
          const st = modules[m.key]
          return (
            <li key={m.key}>
              <Link to={m.route} className="group flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-surface-2">
                <Icon className="size-4 shrink-0 text-muted group-hover:text-brass" aria-hidden />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-ink">{m.title}</span>
                  <span className="mt-0.5 block text-xs leading-relaxed text-muted">{m.lead}</span>
                </span>
                {st.result ? (
                  <Badge tone="brass" dot>Sonuç hazır</Badge>
                ) : hasUnsaved(st) ? (
                  <Badge tone="warning" dot>Taslak</Badge>
                ) : null}
                <ChevronRight className="size-4 shrink-0 text-line-strong transition-colors group-hover:text-brass" aria-hidden />
              </Link>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

export default function HomePage() {
  const nav = useNavigate()
  const health = useHealth()
  const actor = usePrefs((s) => s.actor)
  const modules = useWorkspace((s) => s.modules)
  const current = modules.procurement
  const resume = current.result || hasUnsaved(current)
  return (
    <div className="mx-auto w-full max-w-[1400px] animate-fade px-4 py-8 sm:px-6 lg:px-10">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
        <div className="min-w-0 max-w-2xl">
          <p className="text-sm text-muted">
            {greeting()}
            {actor ? `, ${actor}` : ''}
          </p>
          <h1 className="display mt-1 text-[1.75rem] text-ink">Satın alma kayıtlarınızı inceleyin</h1>
          <p className="mt-2 max-w-[68ch] text-[0.9375rem] leading-relaxed text-muted">
            Sipariş, fatura, kabul ve ödeme kayıtlarınızı yükleyin. Her inceleme adayını hesaplanan olgular, ilgili kayıtlar ve işlem tarihinde geçerli mevzuat
            hükmüyle birlikte görün.
          </p>
        </div>
        <div className="flex flex-col items-start gap-2 sm:items-end">
          <div className="flex flex-wrap gap-2">
            <Button
              variant="primary"
              size="lg"
              icon={resume ? <RotateCw /> : <Upload />}
              onClick={() => nav(resume ? '/satin-alma-inceleme' : '/satin-alma-inceleme?upload=1')}
            >
              {resume ? 'İncelemeye devam et' : 'Dosyamı incele'}
            </Button>
            <Button size="lg" icon={<Sparkles />} onClick={() => nav('/satin-alma-inceleme?example=line_signals')}>
              Örnekle dene
            </Button>
          </div>
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
            Excel veya JSON · en fazla 1 MB
            <button type="button" onClick={() => downloadUrl(endpoints.templateUrl('blank'))} className="inline-flex items-center gap-1 font-semibold text-brass hover:underline">
              <FileSpreadsheet className="size-3.5" /> Boş Excel şablonu
            </button>
          </span>
        </div>
      </header>

      <div className="space-y-6">
        {health.data && !health.data.sources.ready && (
          <Notice tone="warning" title="Mevzuat dosyaları doğrulanamadı">
            Kaynak bütünlüğü doğrulanana kadar mevzuat bağlantıları sınırlı gösterilir.
          </Notice>
        )}
        {health.isError && (
          <Notice
            tone="critical"
            title="Uygulama durumu alınamadı"
            action={
              <Button size="sm" onClick={() => health.refetch()}>
                Yeniden kontrol et
              </Button>
            }
          >
            Sunucu yanıt vermiyor olabilir. Uygulamayı Baslat.cmd ile yeniden açın.
          </Notice>
        )}

        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <RecentCases />
          <div className="space-y-6">
            <ModuleList />
            <FirstSteps />
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="px-5 py-4">
            <h2 className="text-[0.9375rem] font-bold text-ink">Mevzuat kapsamı</h2>
            <p className="mt-1 text-sm leading-relaxed text-muted">
              Kontroller 4734, 4735 ve 5018 sayılı kanunların seçili hükümleriyle, işlem tarihine göre doğrulanmış sürümleriyle eşleştirilir. Yerel model
              kuruluysa her bulgu için kaynaklı gerekçe taslağı yazılabilir.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button asChild size="sm">
                <Link to="/mevzuat">
                  <BookOpen /> Mevzuat kaynakları
                </Link>
              </Button>
              <Button asChild size="sm" variant="ghost">
                <Link to="/yardim#kapsam">
                  <History /> Bu sürüm neyi inceler?
                </Link>
              </Button>
            </div>
            <Disclaimer className="mt-4" />
          </Card>
          <Link to="/arastirma" className="group surface flex items-center gap-4 px-5 py-4 transition-colors hover:border-line-strong">
            <FlaskConical className="size-5 shrink-0 text-muted group-hover:text-brass" aria-hidden />
            <span className="min-w-0 flex-1">
              <span className="block text-[0.9375rem] font-bold text-ink">Araştırma</span>
              <span className="mt-1 block text-sm leading-relaxed text-muted">
                Model başarımı, veri kütüphanesi, tam veri taraması ve değerlendirme ekranları. Tez ölçümleri günlük incelemeden ayrı tutulur.
              </span>
            </span>
            <ArrowRight className="size-4 shrink-0 text-line-strong transition-colors group-hover:text-brass" aria-hidden />
          </Link>
        </div>
      </div>
    </div>
  )
}
