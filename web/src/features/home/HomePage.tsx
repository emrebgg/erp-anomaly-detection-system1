import { Link, useNavigate } from 'react-router'
import { useMemo } from 'react'
import {
  ArrowRight,
  Sparkles,
  Upload,
  FileSpreadsheet,
  FolderOpen,
  Archive,
  ArrowUpRight,
  ShieldCheck,
  BookOpen,
  CircleAlert,
  RotateCw,
  FileText,
  Check,
  History,
  Database,
  SearchCheck,
  Gauge,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, Disclaimer, EmptyState, Notice, Skeleton } from '@/components/ui/primitives'
import { useAllCases, useCases, useHealth } from '@/lib/queries'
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

function StatusOverview() {
  const q = useCases({ limit: 1 })
  const counts = q.data?.counts
  const total = counts ? caseStatusOrder.reduce((n, s) => n + (counts[s] ?? 0), 0) : 0
  return (
    <Card className="overflow-hidden">
      <CardHeader
        eyebrow="Takip"
        title="İnceleme durumları"
        actions={
          <Button asChild variant="ghost" size="sm">
            <Link to="/dosyalar">
              Tümünü gör <ArrowRight />
            </Link>
          </Button>
        }
      />
      <div className="px-5 py-5">
        {q.isLoading ? (
          <Skeleton className="h-16" />
        ) : (
          <>
            <div className="flex h-2 overflow-hidden rounded-full bg-surface-2" aria-hidden>
              {total > 0 &&
                caseStatusOrder.map((s) => (
                  <div
                    key={s}
                    style={{ width: `${((counts?.[s] ?? 0) / total) * 100}%` }}
                    className={cn(
                      'h-full transition-[width] duration-700',
                      { open: 'bg-info', in_review: 'bg-brass', awaiting_documents: 'bg-warning', closed: 'bg-line-strong' }[s],
                    )}
                  />
                ))}
            </div>
            <dl className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
              {caseStatusOrder.map((s) => (
                <Link
                  key={s}
                  to={`/dosyalar?status=${s}`}
                  className="group rounded-md p-1 -m-1 transition-colors hover:bg-surface-2"
                >
                  <dt className="flex items-center gap-1.5 text-xs font-semibold text-muted">
                    <span className={cn('size-1.5 rounded-full', { open: 'bg-info', in_review: 'bg-brass', awaiting_documents: 'bg-warning', closed: 'bg-line-strong' }[s])} />
                    {caseStatus[s]}
                  </dt>
                  <dd className="tnum mt-1 text-2xl font-bold text-ink group-hover:text-brass">{counts?.[s] ?? 0}</dd>
                </Link>
              ))}
            </dl>
          </>
        )}
      </div>
    </Card>
  )
}

function WeeklyTrend() {
  const q = useAllCases()
  const weeks = useMemo(() => {
    const now = new Date()
    const start = new Date(now)
    start.setHours(0, 0, 0, 0)
    start.setDate(start.getDate() - ((start.getDay() + 6) % 7))
    const buckets = Array.from({ length: 8 }, (_, i) => {
      const d = new Date(start)
      d.setDate(d.getDate() - (7 - i) * 7)
      return { from: d, saved: 0, updated: 0 }
    })
    for (const c of q.data?.items ?? []) {
      const t = new Date(c.created_at).getTime()
      const u = new Date(c.updated_at).getTime()
      for (let i = buckets.length - 1; i >= 0; i--) {
        if (t >= buckets[i].from.getTime()) {
          buckets[i].saved++
          break
        }
      }
      for (let i = buckets.length - 1; i >= 0; i--) {
        if (u >= buckets[i].from.getTime()) {
          if (u !== t) buckets[i].updated++
          break
        }
      }
    }
    return buckets
  }, [q.data])
  const max = Math.max(1, ...weeks.map((w) => w.saved + w.updated))
  return (
    <Card>
      <CardHeader eyebrow="Son 8 hafta" title="Kayıt hareketi" description="Kaydedilen ve güncellenen incelemeler" />
      <div className="px-5 pb-5 pt-6">
        <div className="flex h-28 items-end gap-2" role="img" aria-label="Haftalık kayıt hareketi grafiği">
          {weeks.map((w, i) => (
            <div key={i} className="group flex h-full min-w-0 flex-1 flex-col items-center gap-1.5" title={`${w.saved} yeni · ${w.updated} güncelleme`}>
              <div className="relative flex min-h-0 w-full flex-1 flex-col justify-end">
                <div className="w-full rounded-t-[3px] bg-brass/30 transition-all duration-500" style={{ height: `${(w.updated / max) * 100}%` }} />
                <div className="w-full rounded-t-[3px] bg-brass transition-all duration-500" style={{ height: `${(w.saved / max) * 100}%` }} />
                <span className="sr-only">
                  {w.saved} yeni · {w.updated} güncelleme
                </span>
              </div>
              <span className="text-[0.625rem] text-muted">{w.from.toLocaleDateString('tr-TR', { day: '2-digit', month: '2-digit' })}</span>
            </div>
          ))}
        </div>
        <div className="mt-4 flex gap-4 text-xs text-muted">
          <span className="flex items-center gap-1.5"><span className="size-2 rounded-sm bg-brass" /> Kaydedilen</span>
          <span className="flex items-center gap-1.5"><span className="size-2 rounded-sm bg-brass/30" /> Güncellenen</span>
        </div>
      </div>
    </Card>
  )
}

function RecentCases() {
  const q = useCases({ limit: 6 })
  const nav = useNavigate()
  return (
    <Card>
      <CardHeader
        eyebrow="Kayıtlı dosyalar"
        title="Son incelemeler"
        actions={
          <Button asChild variant="ghost" size="sm">
            <Link to="/dosyalar">
              Tümü <ArrowRight />
            </Link>
          </Button>
        }
      />
      {q.isLoading ? (
        <div className="space-y-3 p-5">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}
        </div>
      ) : !q.data?.items.length ? (
        <EmptyState
          icon={<FolderOpen />}
          title="İlk incelemeniz için hazır."
          description="Örnek veriyle başlayın ya da kendi Excel dosyanızı yükleyin. Kaydettiğiniz incelemeler burada listelenir."
          action={
            <Button variant="primary" size="sm" icon={<Sparkles />} onClick={() => nav('/satin-alma-inceleme?example=line_signals')}>
              Örnekle dene
            </Button>
          }
        />
      ) : (
        <ul className="divide-y divide-line">
          {q.data.items.map((c: CaseMeta) => (
            <li key={c.id}>
              <Link to={`/dosyalar/${c.id}`} className="group flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-surface-2/60">
                <span className="grid size-9 shrink-0 place-items-center rounded-md border border-line bg-surface-2 text-muted group-hover:text-brass">
                  <FileText className="size-4" />
                </span>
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

function QuickStart() {
  const nav = useNavigate()
  const modules = useWorkspace((s) => s.modules)
  const resume = MODULE_LIST.find((m) => hasUnsaved(modules[m.key]) || modules[m.key].result)
  const tiles = [
    { label: 'Örnekle dene', hint: 'Sentetik veriyle tam akış', icon: Sparkles, run: () => nav('/satin-alma-inceleme?example=line_signals'), primary: true },
    { label: 'Dosyamı incele', hint: 'Excel veya JSON · 1 MB', icon: Upload, run: () => nav('/satin-alma-inceleme?upload=1') },
    { label: 'Boş şablonu indir', hint: 'Sipariş · Fatura · Ödeme · Kabul', icon: FileSpreadsheet, run: () => downloadUrl(endpoints.templateUrl('blank')) },
    resume
      ? { label: 'Çalışmaya devam et', hint: resume.title, icon: RotateCw, run: () => nav(resume.route) }
      : { label: 'Kayıtlı dosyalar', hint: 'Ara, filtrele, takip et', icon: FolderOpen, run: () => nav('/dosyalar') },
    { label: 'Yedek indir', hint: 'Satın alma dosyaları ve notları', icon: Archive, run: downloadBackup },
    { label: 'Mevzuatta ara', hint: '4734 · 4735 · 5018', icon: BookOpen, run: () => nav('/mevzuat') },
  ]
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      {tiles.map((t, i) => (
        <button
          key={t.label}
          type="button"
          onClick={t.run}
          style={{ animationDelay: `${i * 45}ms` }}
          className={cn(
            'group flex min-h-28 animate-rise flex-col justify-between rounded-lg border p-4 text-left transition-all duration-300 ease-[var(--ease)] hover:-translate-y-0.5 hover:shadow-soft',
            t.primary
              ? 'border-transparent bg-ink text-bg dark:bg-brass dark:text-brass-ink'
              : 'border-line bg-surface hover:border-line-strong',
          )}
        >
          <t.icon className={cn('size-5', t.primary ? 'text-brass dark:text-brass-ink' : 'text-brass')} />
          <span>
            <span className="block text-sm font-bold">{t.label}</span>
            <span className={cn('mt-0.5 block truncate text-xs', t.primary ? 'opacity-70' : 'text-muted')}>{t.hint}</span>
          </span>
        </button>
      ))}
    </div>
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
      <CardHeader eyebrow="Hızlı başlangıç" title="İlk incelemeniz için" />
      <ol className="divide-y divide-line">
        {steps.map((s, i) => (
          <li key={s.label} className="flex items-start gap-4 px-5 py-4">
            <span
              className={cn(
                'tnum grid size-7 shrink-0 place-items-center rounded-full border text-xs font-bold',
                s.done ? 'border-good/30 bg-good-soft text-good' : 'border-line-strong text-ink-2',
              )}
            >
              {s.done ? <Check className="size-3.5" /> : i + 1}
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

export default function HomePage() {
  const nav = useNavigate()
  const health = useHealth()
  const actor = usePrefs((s) => s.actor)
  const modules = useWorkspace((s) => s.modules)
  const current = modules.procurement
  return (
    <div className="animate-fade">
      <section className="grain relative overflow-hidden border-b border-line">
        <div className="mx-auto grid w-full max-w-[1400px] gap-10 px-4 pb-12 pt-12 sm:px-6 lg:grid-cols-[1.25fr_1fr] lg:px-10 lg:pb-16 lg:pt-16">
          <div className="min-w-0">
            <p className="eyebrow flex items-center gap-3">
              <span className="h-px w-8 bg-brass" aria-hidden />
              {greeting()}
              {actor ? `, ${actor}` : ''} · Cerno · Satın alma incelemesi
            </p>
            <h1 className="display mt-6 text-[3.25rem] text-ink sm:text-[4.5rem] xl:text-[5.25rem]">
              Her bulgunun
              <br />
              <em className="text-brass">bir dayanağı</em> olsun.
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-muted">
              Sipariş, fatura, kabul ve ödeme kayıtlarını birleştirin. Her inceleme adayını hesaplanan olgularla, ilgili kayıtlarla ve tarihi doğrulanmış mevzuat
              hükmüyle birlikte görün.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button asChild variant="primary" size="lg" icon={<Database />}>
                <Link to="/veri-kutuphanesi">Veri setlerini analiz et</Link>
              </Button>
              <Button asChild size="lg" icon={<Gauge />}><Link to="/model-basarimi">Model başarımını gör</Link></Button>
              <Button asChild size="lg" icon={<SearchCheck />}>
                <Link to="/tam-veri-analizi">Tam veri setini tara</Link>
              </Button>
              <Button
                variant="secondary"
                size="lg"
                icon={current.result || hasUnsaved(current) ? <RotateCw /> : <Upload />}
                onClick={() => nav(current.result || hasUnsaved(current) ? '/satin-alma-inceleme' : '/satin-alma-inceleme?upload=1')}
              >
                {current.result || hasUnsaved(current) ? 'İncelemeye devam et' : 'Dosyamı incele'}
              </Button>
              <Button size="lg" icon={<Sparkles />} onClick={() => nav('/satin-alma-inceleme?example=line_signals')}>
                Örnekle dene
              </Button>
              <span className="text-xs text-muted">Excel veya JSON · En fazla 1 MB</span>
            </div>
          </div>
          <div className="relative">
            <Link to="/veri-kutuphanesi" className="mb-4 flex items-center gap-4 rounded-lg border border-brass/40 bg-brass-soft/60 p-4 transition-colors hover:bg-brass-soft">
              <Database className="size-6 shrink-0 text-brass" />
              <span className="min-w-0 flex-1"><span className="block text-sm font-bold text-ink">Veri kütüphanesi · kaynak ve kapsam matrisi</span><span className="mt-1 block text-xs leading-relaxed text-muted">Gerçek kayıtlar ve kontrol verileri → kural / ML / süreç → kapsamlı kanıt</span></span>
              <ArrowRight className="size-4 shrink-0 text-brass" />
            </Link>
            <Card className="relative overflow-hidden shadow-soft">
              <div className="flex items-center justify-between border-b border-line px-5 py-3">
                <span className="eyebrow">İnceleme akışı</span>
                <span className="font-mono text-[0.6875rem] text-muted">KAYITTAN KANITA</span>
              </div>
              <ol className="relative px-5 py-5">
                <span className="absolute bottom-10 left-[2.15rem] top-10 w-px bg-gradient-to-b from-brass via-line-strong to-line" aria-hidden />
                {[
                  ['Kayıtları birleştirin', 'Sipariş · Fatura · Ödeme · Kabul', 'Excel’den yapıştırın veya dosya yükleyin.'],
                  ['Bulguları inceleyin', 'Olgu · Kanıt · Hüküm', 'Her adayın hesaplanan değerleri ve ilgili kayıtları.'],
                  ['Dayanağıyla kaydedin', 'PDF · Word · Excel', 'Rapor, yönetici özeti ve eksik belge talep yazısı.'],
                ].map(([t, s, d], i) => (
                  <li key={t} className="relative flex gap-4 py-3">
                    <span className="tnum relative z-10 grid size-8 shrink-0 place-items-center rounded-full border border-brass/40 bg-surface font-mono text-xs font-bold text-brass">
                      {i + 1}
                    </span>
                    <span>
                      <span className="block font-semibold text-ink">{t}</span>
                      <span className="block font-mono text-[0.6875rem] uppercase tracking-wider text-brass">{s}</span>
                      <span className="mt-1 block text-sm text-muted">{d}</span>
                    </span>
                  </li>
                ))}
              </ol>
              <div className="flex items-center gap-2 border-t border-line bg-surface-2/50 px-5 py-3 text-xs text-muted">
                <ShieldCheck className="size-3.5 text-brass" /> Kayıtlar yalnız bu bilgisayarda saklanır.
              </div>
            </Card>
          </div>
        </div>
      </section>

      <div className="mx-auto w-full max-w-[1400px] space-y-8 px-4 py-10 sm:px-6 lg:px-10">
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
            <CircleAlert className="hidden" /> Sunucu yanıt vermiyor olabilir.
          </Notice>
        )}

        <section aria-labelledby="quick">
          <h2 id="quick" className="eyebrow mb-3">
            Hızlı başlat
          </h2>
          <QuickStart />
        </section>

        <div className="grid items-start gap-6 xl:grid-cols-[1.4fr_1fr]">
          <RecentCases />
          <div className="space-y-6">
            <StatusOverview />
            <WeeklyTrend />
          </div>
        </div>

        <section aria-labelledby="modules">
          <div className="mb-4 flex items-end justify-between">
            <div>
              <p className="eyebrow">Diğer inceleme alanları</p>
              <h2 id="modules" className="mt-1 text-lg font-bold text-ink">
                Süreç boyunca beş ayrı mercek
              </h2>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            {MODULE_LIST.map((m, i) => {
              const Icon = MODULE_ICON[m.key]
              const st = modules[m.key]
              return (
                <Link
                  key={m.key}
                  to={m.route}
                  style={{ animationDelay: `${i * 50}ms` }}
                  className="group flex animate-rise flex-col rounded-lg border border-line bg-surface p-5 transition-all duration-300 ease-[var(--ease)] hover:-translate-y-0.5 hover:border-line-strong hover:shadow-soft"
                >
                  <div className="flex items-center justify-between">
                    <span className="grid size-10 place-items-center rounded-md bg-surface-2 text-brass">
                      <Icon className="size-5" />
                    </span>
                    {st.result ? <Badge tone="brass" dot>Sonuç hazır</Badge> : hasUnsaved(st) ? <Badge tone="warning" dot>Taslak</Badge> : null}
                  </div>
                  <span className="mt-4 font-bold text-ink">{m.title}</span>
                  <span className="mt-1 flex-1 text-sm leading-relaxed text-muted">{m.lead}</span>
                  <span className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-brass">
                    Aç <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
                  </span>
                </Link>
              )
            })}
          </div>
        </section>

        <div className="grid gap-6 lg:grid-cols-2">
          <FirstSteps />
          <Card>
            <CardHeader eyebrow="Kapsam" title="Mevzuat ve yazılı açıklamalar" />
            <div className="space-y-4 px-5 py-5 text-sm text-muted">
              <p>
                Kontroller 4734, 4735 ve 5018 sayılı kanunların seçili hükümleriyle ve işlem tarihine göre doğrulanmış sürümleriyle eşleştirilir. Yerel model
                kuruluysa her bulgu için kaynaklı gerekçe taslağı yazılabilir.
              </p>
              <div className="flex flex-wrap gap-2">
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
              <Disclaimer />
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
