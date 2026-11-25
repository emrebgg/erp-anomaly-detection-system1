import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useQueryClient } from '@tanstack/react-query'
import {
  LifeBuoy,
  Cpu,
  RefreshCw,
  FileSpreadsheet,
  Archive,
  ArchiveRestore,
  HardDrive,
  Keyboard,
  Power,
  ListChecks,
  Copy,
  FileJson,
  Sparkles,
  Terminal,
} from 'lucide-react'
import { useCoverage, useHealth, useModelStatus, useProfile, qk, invalidateCases } from '@/lib/queries'
import { endpoints } from '@/lib/api/endpoints'
import { errorMessage } from '@/lib/api/client'
import type { BackupPreview } from '@/lib/api/types'
import { modelState } from '@/lib/labels'
import { downloadUrl, copyText } from '@/lib/download'
import { downloadBackup } from '@/lib/globalActions'
import { fmt } from '@/lib/format'
import { SHORTCUTS, label as keyLabel } from '@/lib/hotkeys'
import { usePrefs } from '@/stores/prefs'
import { useActions } from '@/stores/actions'
import { announceCasesChanged } from '@/lib/sync'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, Disclaimer, Kbd, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/overlay'

const TOC = [
  ['yerel-model', 'Yerel model'],
  ['sablonlar', 'Dosyanızı hazırlayın'],
  ['yedek', 'Yedekleme'],
  ['kapsam', 'Bu sürüm neyi inceler?'],
  ['uygulama', 'Bu bilgisayardaki uygulama'],
  ['kisayollar', 'Kısayollar'],
  ['durdur', 'Uygulamayı durdur'],
] as const

function Section({ id, icon, title, description, children, actions }: { id: string; icon: React.ReactNode; title: string; description?: string; children: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader eyebrow={<span className="flex items-center gap-1.5 [&_svg]:size-3.5 [&_svg]:text-brass">{icon}{title}</span>} title={description ?? title} actions={actions} />
      <div className="px-5 py-5">{children}</div>
    </Card>
  )
}

function Cmd({ children }: { children: string }) {
  return (
    <div className="group flex items-center justify-between gap-3 rounded-md bg-shell px-3 py-2 font-mono text-xs text-shell-ink">
      <span className="flex items-center gap-2"><Terminal className="size-3.5 text-brass" />{children}</span>
      <button onClick={() => copyText(children).then(() => toast('Komut kopyalandı'))} className="text-shell-muted hover:text-shell-ink" aria-label="Komutu kopyala"><Copy className="size-3.5" /></button>
    </div>
  )
}

export default function HelpPage() {
  const qc = useQueryClient()
  const model = useModelStatus()
  const health = useHealth()
  const profile = useProfile()
  const coverage = useCoverage()
  const lastBackup = usePrefs((s) => s.lastBackupAt)
  const setPrefs = usePrefs((s) => s.set)
  const setShortcuts = useActions((s) => s.setShortcuts)
  const [preview, setPreview] = useState<BackupPreview | null>(null)
  const previewRequest = useRef(0)
  const [backupName, setBackupName] = useState('')
  const [pickingBackup, setPickingBackup] = useState(false)
  const [restoring, setRestoring] = useState(false)
  const [stopOpen, setStopOpen] = useState(false)
  const [stopped, setStopped] = useState(false)
  const st = model.data ? modelState[model.data.state] : null

  const pickBackup = async (f?: File | null) => {
    if (!f || restoring) return
    const request = ++previewRequest.current
    setPreview(null)
    setBackupName(f.name)
    setPickingBackup(true)
    try {
      const result = await endpoints.backup.preview(f)
      if (request === previewRequest.current) setPreview(result)
    } catch (e) {
      if (request === previewRequest.current) toast.error('Yedek dosyası okunamadı', { description: errorMessage(e) })
    } finally {
      if (request === previewRequest.current) setPickingBackup(false)
    }
  }
  const restore = async () => {
    if (!preview || restoring || pickingBackup) return
    setRestoring(true)
    try {
      const r = await endpoints.backup.restore(preview.preview_id)
      toast.success(`${r.added} kayıt eklendi`, { description: r.skipped ? `${r.skipped} kayıt zaten vardı; değiştirilmedi.` : 'Mevcut kayıtların üzerine yazılmadı.' })
      setPreview(null)
      invalidateCases()
      announceCasesChanged()
    } catch (e) {
      toast.error('Geri yükleme yapılamadı', { description: errorMessage(e) })
    } finally {
      setRestoring(false)
    }
  }
  const stop = async () => {
    if (!profile.data) return
    try {
      await endpoints.stop(profile.data.instance_id)
      setStopped(true)
      setStopOpen(false)
    } catch (e) {
      toast.error('Uygulama durdurulamadı', { description: errorMessage(e) })
    }
  }

  if (stopped)
    return (
      <Page>
        <div className="mx-auto max-w-lg py-20 text-center">
          <Power className="mx-auto size-10 text-brass" />
          <h1 className="display mt-6 text-5xl text-ink">Uygulama kapatıldı.</h1>
          <p className="mt-4 text-muted">Kayıtlarınız korundu. Bu sekmeyi kapatabilirsiniz. Yeniden açmak için <strong>Baslat.cmd</strong> dosyasını çalıştırın.</p>
        </div>
      </Page>
    )

  return (
    <Page>
      <PageHeader eyebrow={<><LifeBuoy className="size-3.5 text-brass" /> Kaynaklar ve destek</>} title="Yardım ve yedekleme" lead="Yerel model kurulumu, dosya şablonları, yedekleme, kapsam bilgisi ve kısayollar." />
      <div className="grid gap-8 lg:grid-cols-[14rem_1fr]">
        <nav aria-label="Bölümler" className="hidden lg:block">
          <ul className="sticky top-24 space-y-0.5 border-l border-line">
            {TOC.map(([id, t]) => (
              <li key={id}><a href={`#${id}`} className="-ml-px block border-l-2 border-transparent py-1.5 pl-4 text-sm text-muted hover:border-brass hover:text-ink">{t}</a></li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0 space-y-6">
          <Section
            id="yerel-model"
            icon={<Cpu />}
            title="Yerel model"
            description="Yazılı açıklamalar için yerel Ollama modeli"
            actions={<Button size="sm" variant="ghost" icon={<RefreshCw />} onClick={() => qc.invalidateQueries({ queryKey: qk.model })} loading={model.isFetching}>Bağlantıyı yenile</Button>}
          >
            <div className="flex flex-wrap items-center gap-3">
              {st ? <Badge tone={st.tone} dot>{st.label}</Badge> : <Skeleton className="h-6 w-28" />}
              {model.data && <span className="font-mono text-xs text-muted">{model.data.model}</span>}
              {model.data?.checked_at && <span className="text-xs text-muted">· {fmt.dateTime(model.data.checked_at)}</span>}
            </div>
            <p className="mt-3 text-sm text-muted">{st?.hint} Kural tabanlı inceleme, kayıt ve raporlar model olmadan çalışır.</p>
            <ol className="mt-5 space-y-3 text-sm text-ink-2">
              <li><span className="mr-2 font-mono text-xs font-bold text-brass">01</span>Ollama 0.40.14 sürümünü kurun ve çalıştırın.</li>
              <li className="space-y-2"><span className="mr-2 font-mono text-xs font-bold text-brass">02</span>Modeli indirin:<Cmd>ollama pull gemma4:12b-it-q4_K_M</Cmd></li>
              <li><span className="mr-2 font-mono text-xs font-bold text-brass">03</span>“Bağlantıyı yenile” ile durumu kontrol edin. İlk yükleme birkaç dakika sürebilir.</li>
            </ol>
            <Notice tone="info" className="mt-5">Model yalnız bu bilgisayardaki 127.0.0.1:11434 adresinden çağrılır; internet bağlantısı kullanılmaz.</Notice>
          </Section>

          <Section id="sablonlar" icon={<FileSpreadsheet />} title="Dosyanızı hazırlayın" description="Şablonlar ve örnek dosyalar">
            <div className="grid gap-3 sm:grid-cols-2">
              {[
                ['Boş Excel şablonu', 'Sipariş, fatura, ödeme, kabul ve kalem sayfaları', () => downloadUrl(endpoints.templateUrl('blank')), FileSpreadsheet],
                ['Doldurulmuş Excel örneği', 'Sentetik örnek; alanların nasıl doldurulduğunu gösterir', () => downloadUrl(endpoints.templateUrl('example')), FileSpreadsheet],
                ['Yıllık alım · boş şablon', 'Bağlam, Bütçeler, Ödenekler, Harcamalar, Kurul görüşleri', () => downloadUrl(endpoints.module.budgetTemplateUrl('blank')), FileSpreadsheet],
                ['Yıllık alım · doldurulmuş örnek', 'Sentetik yıllık veri', () => downloadUrl(endpoints.module.budgetTemplateUrl('example')), FileSpreadsheet],
                ['İhale · örnek JSON', 'İhale ve bildirim kayıtları', () => downloadUrl(endpoints.module.exampleUrl('tender')), FileJson],
                ['Sözleşme · örnek JSON', 'Sözleşme, iş artışı ve devir kayıtları', () => downloadUrl(endpoints.module.exampleUrl('contract')), FileJson],
              ].map(([t, d, fn, I]: any) => (
                <button key={t} onClick={fn} className="flex items-start gap-3 rounded-lg border border-line p-4 text-left transition-all hover:-translate-y-0.5 hover:border-line-strong hover:shadow-soft">
                  <I className="mt-0.5 size-5 shrink-0 text-brass" />
                  <span><span className="block text-sm font-bold text-ink">{t}</span><span className="block text-xs text-muted">{d}</span></span>
                </button>
              ))}
            </div>
            <ul className="mt-5 list-disc space-y-1.5 pl-5 text-sm text-muted">
              <li>Kimlikleri ve kayıtlar arasındaki bağlantıları koruyun; formülleri değer olarak yapıştırın.</li>
              <li>Bilinmeyen değerleri tahmin etmeyin. Boş sayı “bilinmiyor”, sıfır “açıkça yok” anlamına gelir.</li>
              <li>Fatura, ödeme, sipariş ve kalem durumlarını açıkça yazın; eksik durum onaylı varsayılmaz.</li>
              <li>Sınırlar: 1 MB dosya, ana tablolarda 200, kalemlerde 400 satır.</li>
            </ul>
          </Section>

          <Section id="yedek" icon={<Archive />} title="Yedekleme" description="İncelemelerinizi yedekleyin">
            <div className="flex flex-wrap items-center gap-3">
              <Button variant="primary" icon={<Archive />} onClick={downloadBackup}>Yedek indir</Button>
              <label>
                <input type="file" accept=".gz,application/gzip" className="sr-only" disabled={restoring} onChange={(e) => { pickBackup(e.target.files?.[0]); e.target.value = '' }} />
                <span className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-4 text-sm font-semibold hover:bg-surface-2"><ArchiveRestore className="size-4" />{pickingBackup ? 'Yedek doğrulanıyor…' : 'Yedek dosyası seç'}</span>
              </label>
              <span className="text-xs text-muted">{lastBackup ? `Son yedek ${fmt.relative(lastBackup)}` : 'Bu tarayıcıdan henüz yedek alınmadı'}</span>
            </div>
            <p className="mt-4 text-sm text-muted">Yedek; Kayıtlı dosyalar ekranındaki satın alma dosyalarını, notlarını ve işlem geçmişini içerir ve şifrelenmemiştir. Geri yükleme yalnız yeni kayıtları ekler, mevcutların üzerine yazmaz.</p>
            <p className="mt-3 text-sm text-muted">Fatura inceleme dosyaları ve veri kütüphanesi analizleri bu yedeğe dahil değildir. Tüm çalışmalarınızı taşımak için uygulamayı kapatıp aşağıda gösterilen veri klasörünün tamamını kopyalayın.</p>
          </Section>

          <Section id="kapsam" icon={<ListChecks />} title="Bu sürüm neyi inceler?" description="Kapsam ve sınırlar">
            {coverage.isLoading ? <Skeleton className="h-40" /> : coverage.data && (
              <div className="space-y-5">
                <div className="grid gap-3 md:grid-cols-2">
                  {coverage.data.supported_stages.map((s) => (
                    <div key={s.stage} className="rounded-lg border border-line p-4">
                      <p className="font-semibold text-ink">{s.stage}</p>
                      <ul className="mt-2 space-y-1 text-sm text-muted">{s.controls.map((c) => <li key={c} className="flex gap-2"><span className="mt-2 size-1 shrink-0 rounded-full bg-brass" />{c}</li>)}</ul>
                    </div>
                  ))}
                </div>
                <div>
                  <p className="eyebrow mb-2">Otomatik incelenmeyenler</p>
                  <ul className="flex flex-wrap gap-1.5">{coverage.data.not_automatically_audited.map((n) => <li key={n} className="max-w-full"><Badge className="h-auto whitespace-normal py-1 leading-relaxed">{n}</Badge></li>)}</ul>
                </div>
                {[coverage.data.institution_policy, coverage.data.legal_policy, coverage.data.known_source_gap].filter(Boolean).map((t, i) => <p key={i} className="text-sm text-muted">{t}</p>)}
              </div>
            )}
          </Section>

          <Section id="uygulama" icon={<HardDrive />} title="Bu bilgisayardaki uygulama" description="Sürüm, kayıtlar ve veri klasörü">
            {health.data ? (
              <dl className="grid grid-cols-1 gap-x-6 gap-y-3 text-sm sm:grid-cols-[12rem_minmax(0,1fr)]">
                <dt className="text-muted">Sürüm</dt><dd className="font-semibold">{health.data.version}{profile.data && <span className="ml-2 font-mono text-xs text-muted">{profile.data.build_id.slice(0, 12)}</span>}</dd>
                <dt className="text-muted">Kayıtlı inceleme</dt><dd className="tnum font-semibold">{health.data.saved_cases}</dd>
                <dt className="text-muted">Mevzuat belgeleri</dt><dd>{health.data.sources.verified_documents} / {health.data.sources.total_documents} doğrulandı</dd>
                <dt className="text-muted">Veri klasörü</dt>
                <dd className="flex min-w-0 items-center gap-2 font-mono text-xs"><span className="min-w-0 break-all">{health.data.storage_path}</span><button onClick={() => copyText(health.data!.storage_path).then(() => toast('Yol kopyalandı'))} className="shrink-0 text-muted hover:text-ink" aria-label="Yolu kopyala"><Copy className="size-3.5" /></button></dd>
                <dt className="text-muted">Hata kayıtları</dt><dd className="min-w-0 break-all font-mono text-xs">{health.data.storage_path}\logs</dd>
              </dl>
            ) : <Skeleton className="h-28" />}
          </Section>

          <Section id="kisayollar" icon={<Keyboard />} title="Kısayollar" description="Klavyeyle daha hızlı" actions={<Button size="sm" variant="ghost" onClick={() => setShortcuts(true)}>Tam liste</Button>}>
            <div className="grid gap-x-8 gap-y-2 sm:grid-cols-2">
              {SHORTCUTS.flatMap((g) => g.items).slice(0, 12).map((s) => (
                <div key={s.keys} className="flex items-center justify-between gap-3 border-b border-line py-1.5 text-sm">
                  <span className="text-ink-2">{s.label}</span>
                  <span className="flex gap-1">{keyLabel(s.keys).split(' ').filter((k) => k !== 'sonra').map((k, i) => <Kbd key={i} className="text-ink-2">{k}</Kbd>)}</span>
                </div>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button size="sm" variant="ghost" icon={<Sparkles />} onClick={() => setPrefs({ whatsNewSeen: null })}>Yenilikleri yeniden göster</Button>
              <Button size="sm" variant="ghost" icon={<Sparkles />} onClick={() => { setPrefs({ tourDone: false }); window.scrollTo({ top: 0 }) }}>Tanıtım turunu başlat</Button>
            </div>
          </Section>

          <Section id="durdur" icon={<Power />} title="Uygulamayı durdur" description="Tarayıcıyı kapatmak uygulamayı durdurmaz">
            <p className="text-sm text-muted">İşiniz bittiğinde uygulamayı buradan veya <strong>Durdur.cmd</strong> ile kapatabilirsiniz. Yeni sürüme geçmeden önce eski sürümü durdurun.</p>
            <Button className="mt-4" variant="danger-ghost" icon={<Power />} onClick={() => setStopOpen(true)} disabled={!profile.data}>Uygulamayı durdur</Button>
          </Section>
          <Disclaimer />
        </div>
      </div>

      <Dialog
        open={!!preview}
        onOpenChange={(o) => !o && !restoring && setPreview(null)}
        title="Yedek önizlemesi"
        description="Henüz hiçbir şey değişmedi. Eklemeyi onaylayın."
        size="sm"
        footer={<><Button variant="ghost" disabled={restoring} onClick={() => setPreview(null)}>Vazgeç</Button><Button variant="primary" loading={restoring} disabled={!preview?.new || pickingBackup} onClick={restore}>{preview?.new ?? 0} yeni kaydı ekle</Button></>}
      >
        <p className="mb-4 break-all text-sm text-muted">{backupName}</p>
        {preview && (
          <dl className="grid grid-cols-2 gap-4">
            {[['Toplam', preview.total], ['Yeni', preview.new], ['Zaten var', preview.existing], ['Çakışan', preview.conflicts]].map(([k, v]) => (
              <div key={k as string} className="rounded-lg border border-line p-3"><dt className="text-xs text-muted">{k}</dt><dd className="tnum text-2xl font-bold">{v}</dd></div>
            ))}
          </dl>
        )}
        <p className="mt-4 text-xs text-muted">Mevcut kayıtların üzerine yazılmaz. Silinmiş bir kayıt eski yedekten geri gelebilir.</p>
      </Dialog>
      <Dialog
        open={stopOpen}
        onOpenChange={setStopOpen}
        title="Uygulama durdurulsun mu?"
        description="Kaydedilmemiş çalışmalar kaybolur. Kayıtlı incelemeler korunur."
        size="sm"
        footer={<><Button variant="ghost" onClick={() => setStopOpen(false)}>Vazgeç</Button><Button variant="danger" icon={<Power />} onClick={stop}>Durdur</Button></>}
      />
    </Page>
  )
}
