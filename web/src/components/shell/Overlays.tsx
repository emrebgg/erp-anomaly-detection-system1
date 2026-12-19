import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { WifiOff, RefreshCw, Sparkles, Plus, Upload, FileDown, Command as CmdIcon, X } from 'lucide-react'
import { Dialog } from '@/components/ui/overlay'
import { Kbd } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { SHORTCUTS, label as keyLabel } from '@/lib/hotkeys'
import { useActions } from '@/stores/actions'
import { useHealth, useProfile } from '@/lib/queries'
import { usePrefs } from '@/stores/prefs'
import { cn } from '@/lib/cn'

export function ShortcutsDialog() {
  const open = useActions((s) => s.shortcuts)
  const set = useActions((s) => s.setShortcuts)
  return (
    <Dialog open={open} onOpenChange={set} title="Klavye kısayolları" description="Metin alanındayken tek tuşlu kısayollar devre dışıdır." size="lg">
      <div className="grid gap-8 sm:grid-cols-2">
        {SHORTCUTS.map((g) => (
          <section key={g.group}>
            <h3 className="eyebrow mb-3">{g.group}</h3>
            <ul className="divide-y divide-line">
              {g.items.map((s) => (
                <li key={s.keys} className="flex items-center justify-between gap-4 py-2 text-sm">
                  <span className="text-ink-2">{s.label}</span>
                  <span className="flex shrink-0 items-center gap-1">
                    {keyLabel(s.keys)
                      .split(' sonra ')
                      .map((part, i) => (
                        <span key={i} className="flex items-center gap-1">
                          {i > 0 && <span className="text-xs text-muted">sonra</span>}
                          {part.split(' ').map((k) => (
                            <Kbd key={k} className="text-ink-2">{k}</Kbd>
                          ))}
                        </span>
                      ))}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </Dialog>
  )
}

export function ConnectionBanner() {
  const health = useHealth()
  const profile = useProfile()
  const firstBuild = useRef<string | null>(null)
  const [newBuild, setNewBuild] = useState(false)
  useEffect(() => {
    const b = profile.data?.build_id
    if (!b) return
    if (!firstBuild.current) firstBuild.current = b
    else if (b !== firstBuild.current) setNewBuild(true)
  }, [profile.data?.build_id])
  const offline = health.isError && (health.error as { status?: number })?.status === 0
  if (offline)
    return (
      <div role="alert" className="flex items-center gap-3 bg-critical px-4 py-2.5 text-sm font-medium text-white sm:px-8" data-no-print>
        <WifiOff className="size-4 shrink-0" />
        <span className="flex-1">Uygulama sunucusuna ulaşılamıyor. <strong>Baslat.cmd</strong> dosyasını çalıştırın; çalışmanız bu pencerede korunur.</span>
        <Button size="sm" variant="ghost" className="text-white hover:bg-white/15" onClick={() => health.refetch()} icon={<RefreshCw />}>
          Yeniden dene
        </Button>
      </div>
    )
  if (newBuild)
    return (
      <div role="status" className="flex items-center gap-3 bg-brass px-4 py-2.5 text-sm font-medium text-brass-ink sm:px-8" data-no-print>
        <Sparkles className="size-4 shrink-0" />
        <span className="flex-1">Uygulamanın yeni bir sürümü açıldı. Kaydedilmemiş işinizi kaydedip sayfayı yenileyin.</span>
        <Button size="sm" variant="ghost" className="hover:bg-black/10" onClick={() => location.reload()}>
          Yenile
        </Button>
      </div>
    )
  return null
}

export function MobileFab() {
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const setPalette = useActions((s) => s.setPalette)
  const setExportOpen = useActions((s) => s.setExportOpen)
  const target = useActions((s) => s.exportTarget)
  const items = [
    { label: 'Yeni inceleme', icon: <Plus />, run: () => nav('/satin-alma-inceleme?new=1') },
    { label: 'Dosya yükle', icon: <Upload />, run: () => nav('/satin-alma-inceleme?upload=1') },
    ...(target ? [{ label: 'Dışa aktar', icon: <FileDown />, run: () => setExportOpen(true) }] : []),
    { label: 'Komutlar', icon: <CmdIcon />, run: () => setPalette(true) },
  ]
  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-2 lg:hidden" data-no-print>
      {open &&
        items.map((it, i) => (
          <button
            key={it.label}
            onClick={() => {
              setOpen(false)
              it.run()
            }}
            style={{ animationDelay: `${i * 40}ms` }}
            className="flex h-11 animate-rise items-center gap-2 rounded-full border border-line bg-surface pl-4 pr-5 text-sm font-semibold text-ink shadow-float [&_svg]:size-4 [&_svg]:text-brass"
          >
            {it.icon}
            {it.label}
          </button>
        ))}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={open ? 'Hızlı menüyü kapat' : 'Hızlı menüyü aç'}
        className={cn(
          'grid size-14 place-items-center rounded-full bg-ink text-bg shadow-float transition-transform duration-300 dark:bg-brass dark:text-brass-ink',
          open && 'rotate-45',
        )}
      >
        {open ? <X className="size-5 -rotate-45" /> : <Plus className="size-5" />}
      </button>
    </div>
  )
}

const WHATS_NEW_VERSION = '2.0'

export function WhatsNew() {
  const seen = usePrefs((s) => s.whatsNewSeen)
  const mode = usePrefs((s) => s.mode)
  const set = usePrefs((s) => s.set)
  const open = seen !== WHATS_NEW_VERSION
  const close = () => set({ whatsNewSeen: WHATS_NEW_VERSION })
  const reportEntry: [string, string] = [
    'Rapor ve takip',
    'Kayıtlı incelemelere durum ve not ekleyin; PDF, Word ve Excel çıktıları bu bilgisayarda üretilir.',
  ]
  const modeEntry: [string, string] = [
    'İki görünüm',
    'Sağ üstten Kullanıcı ve Yönetici görünümü arasında geçebilirsiniz; yönetici görünümü ölçüm ve araştırma ekranlarını da gösterir.',
  ]
  const items: [string, string][] =
    mode === 'user'
      ? [
          ['Defter denetimi', 'Bir yıllık satın alma defterini yükleyin veya örnek defterle deneyin; mükerrer fatura, fazla ödeme, bölünmüş alım gibi riskleri kanıtlarıyla görürsünüz.'],
          ['Tek dosya incelemesi', 'Bir alımın sipariş, fatura, kabul ve ödeme kayıtlarını adım adım kontrol edin.'],
          reportEntry,
          modeEntry,
        ]
      : [
          ['Anomali analizi ve ERP denetimi', 'Kart ödemelerinde sahtecilik adaylarını ve bir yıllık satın alma defterindeki mükerrer fatura, fazla ödeme, bölünmüş alım gibi uyarıları kanıtlarıyla gösterir.'],
          ['Önce inceleme', 'Kendi Excel veya JSON dosyanızı yükleyin ya da örnekle deneyin. Her bulgu hesaplanan olgular, ilgili kayıtlar ve işlem tarihinde geçerli mevzuatla gelir.'],
          ['Araştırma ayrı bölümde', 'Model başarımı, veri kütüphanesi ve tam veri taraması menüdeki Araştırma grubunda toplanır; günlük işe karışmaz.'],
          reportEntry,
          ['Komut paleti', `${keyLabel('mod+k')} ile her ekrana, işleme ve kayıtlı incelemeye yazarak ulaşın.`],
          modeEntry,
        ]
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => !o && close()}
      title={<span className="wordmark text-3xl">Cerno</span>}
      description="Ödeme ve satın alma kayıtlarındaki anomalileri mevzuat dayanağıyla inceleyen yerel uygulama. Verileriniz bu bilgisayardan çıkmaz."
      size="md"
      footer={
        <Button variant="primary" onClick={close}>
          Başlayalım
        </Button>
      }
    >
      <ul className="grid gap-4">
        {items.map(([t, d]) => (
          <li key={t}>
            <span>
              <span className="block font-semibold text-ink">{t}</span>
              <span className="block text-sm text-muted">{d}</span>
            </span>
          </li>
        ))}
      </ul>
    </Dialog>
  )
}
