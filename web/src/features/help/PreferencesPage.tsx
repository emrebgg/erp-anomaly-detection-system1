import { useState } from 'react'
import { toast } from 'sonner'
import { clear as idbClear } from 'idb-keyval'
import { SlidersHorizontal, Sun, Moon, Monitor, Type, Bell, ImagePlus, X, Plus, Trash2, RotateCcw, GripVertical } from 'lucide-react'
import { usePrefs, DEFAULT_SNIPPETS, type QuickActionId } from '@/stores/prefs'
import { QUICK_ACTIONS } from '@/lib/globalActions'
import { ALL_NAV } from '@/lib/nav'
import { institutionType } from '@/lib/labels'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Card, CardHeader, Field, Input, NativeSelect } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Segmented, Switch } from '@/components/ui/overlay'
import { cn } from '@/lib/cn'

function Block({ id, title, eyebrow, children }: { id?: string; title: string; eyebrow: string; children: React.ReactNode }) {
  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader eyebrow={eyebrow} title={title} />
      <div className="space-y-4 px-5 py-5">{children}</div>
    </Card>
  )
}

export default function PreferencesPage() {
  const p = usePrefs()
  const [snippet, setSnippet] = useState('')
  const [dragIdx, setDragIdx] = useState<number | null>(null)
  const allQuick = Object.keys(QUICK_ACTIONS) as QuickActionId[]

  const onLogo = (f?: File | null) => {
    if (!f) return
    if (!/image\/(png|jpeg)/.test(f.type)) return toast.error('PNG veya JPG seçin')
    if (f.size > 400 * 1024) return toast.error('Logo en fazla 400 KB olabilir')
    const r = new FileReader()
    r.onload = () => {
      p.set({ report: { ...p.report, logo: String(r.result) } })
      toast.success('Logo eklendi')
    }
    r.readAsDataURL(f)
  }

  return (
    <Page>
      <PageHeader eyebrow={<><SlidersHorizontal className="size-3.5 text-brass" /> Tercihler</>} title="Tercihler" lead="Görünüm, kısayol çubuğu, rapor kimliği ve not şablonları. Tercihler yalnız bu tarayıcıda saklanır." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Block eyebrow="Görünüm" title="Tema ve yoğunluk">
          <Field label="Tema">
            <Segmented label="Tema" value={p.theme} onChange={(v) => p.set({ theme: v })} options={[{ value: 'light', label: 'Açık', icon: <Sun /> }, { value: 'dark', label: 'Koyu', icon: <Moon /> }, { value: 'system', label: 'Sistem', icon: <Monitor /> }]} />
          </Field>
          <Field label="Yoğunluk" hint="Sıkı mod tablolarda daha fazla satır gösterir.">
            <Segmented label="Yoğunluk" value={p.density} onChange={(v) => p.set({ density: v })} options={[{ value: 'comfortable', label: 'Rahat' }, { value: 'compact', label: 'Sıkı' }]} />
          </Field>
          <Field label={<span className="flex items-center gap-1.5"><Type className="size-3.5" /> Yazı boyutu · %{Math.round(p.fontScale * 100)}</span>}>
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={() => p.set({ fontScale: Math.max(0.875, +(p.fontScale - 0.0625).toFixed(4)) })} aria-label="Küçült">A−</Button>
              <input type="range" min={0.875} max={1.25} step={0.0625} value={p.fontScale} onChange={(e) => p.set({ fontScale: Number(e.target.value) })} className="flex-1 accent-[var(--brass)]" aria-label="Yazı boyutu" />
              <Button size="sm" onClick={() => p.set({ fontScale: Math.min(1.25, +(p.fontScale + 0.0625).toFixed(4)) })} aria-label="Büyüt">A+</Button>
            </div>
          </Field>
          <Switch id="pref-motion" checked={p.reducedMotion} onChange={(v) => p.set({ reducedMotion: v })} label="Hareketi azalt" description="Animasyonları ve geçişleri kapatır." />
          <Switch id="pref-contrast" checked={p.highContrast} onChange={(v) => p.set({ highContrast: v })} label="Yüksek kontrast" description="Çizgileri ve ikincil metni koyulaştırır." />
          <Switch id="pref-sidebar" checked={p.sidebarCollapsed} onChange={(v) => p.set({ sidebarCollapsed: v })} label="Kenar çubuğunu daralt" />
        </Block>

        <Block eyebrow="Çalışma" title="Kişisel ayarlar">
          <Field label="Notlarda kullanılacak ad" htmlFor="pref-actor" hint="Kayıt geçmişinde görünür; kimlik doğrulaması yapılmaz.">
            <Input id="pref-actor" value={p.actor} maxLength={120} onChange={(e) => p.set({ actor: e.target.value })} placeholder="Yerel kullanıcı" />
          </Field>
          <Field label="Açılış ekranı" htmlFor="pref-start">
            <NativeSelect id="pref-start" value={p.startPage} onChange={(v) => p.set({ startPage: v })} options={ALL_NAV.map((n) => [n.to, n.label] as [string, string])} />
          </Field>
          <Switch
            id="pref-notify"
            checked={p.notifyOnFinish}
            onChange={async (v) => {
              if (v && 'Notification' in window && Notification.permission !== 'granted') {
                const r = await Notification.requestPermission()
                if (r !== 'granted') return toast.error('Bildirim izni verilmedi')
              }
              p.set({ notifyOnFinish: v })
            }}
            label={<span className="flex items-center gap-1.5"><Bell className="size-3.5" /> Uzun işlem bitince bildir</span>}
            description="Sekme arka plandayken inceleme veya model açıklaması tamamlanınca masaüstü bildirimi gösterir."
          />
        </Block>

        <Block eyebrow="Hızlı işlemler" title="Üst çubuktaki kısayol butonları">
          <p className="text-sm text-muted">Görünecek butonları seçin, sürükleyerek sıralayın.</p>
          <ul className="space-y-1.5">
            {p.quickActions.map((id, i) => (
              <li
                key={id}
                draggable
                onDragStart={() => setDragIdx(i)}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => {
                  if (dragIdx === null || dragIdx === i) return
                  const n = p.quickActions.slice()
                  const [m] = n.splice(dragIdx, 1)
                  n.splice(i, 0, m)
                  p.set({ quickActions: n })
                  setDragIdx(null)
                }}
                className={cn('flex items-center gap-3 rounded-md border border-line bg-surface px-3 py-2 text-sm', dragIdx === i && 'opacity-50')}
              >
                <GripVertical className="size-4 cursor-grab text-muted" />
                <span className="[&_svg]:size-4 [&_svg]:text-brass">{QUICK_ACTIONS[id].icon}</span>
                <span className="flex-1 font-semibold">{QUICK_ACTIONS[id].label}</span>
                {id !== 'new-review' && (
                  <button onClick={() => p.set({ quickActions: p.quickActions.filter((x) => x !== id) })} className="text-muted hover:text-critical" aria-label={`${QUICK_ACTIONS[id].label} kaldır`}><X className="size-4" /></button>
                )}
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-1.5">
            {allQuick.filter((id) => !p.quickActions.includes(id)).map((id) => (
              <Button key={id} size="sm" variant="ghost" icon={<Plus />} onClick={() => p.set({ quickActions: [...p.quickActions, id] })}>{QUICK_ACTIONS[id].label}</Button>
            ))}
          </div>
        </Block>

        <Block id="rapor" eyebrow="Belgeler" title="Rapor kimliği">
          <p className="text-sm text-muted">PDF ve Word belgelerinin kapağında, üst bilgisinde ve belge talep yazısında kullanılır.</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Kurum adı" htmlFor="r-inst"><Input id="r-inst" value={p.report.institution} onChange={(e) => p.set({ report: { ...p.report, institution: e.target.value } })} placeholder="ör. Şehir Hastanesi" /></Field>
            <Field label="Birim" htmlFor="r-unit"><Input id="r-unit" value={p.report.unit} onChange={(e) => p.set({ report: { ...p.report, unit: e.target.value } })} placeholder="ör. İç Denetim Birimi" /></Field>
            <Field label="Hazırlayan" htmlFor="r-prep" hint="Boşsa notlarda kullanılan ad yazılır."><Input id="r-prep" value={p.report.preparer} onChange={(e) => p.set({ report: { ...p.report, preparer: e.target.value } })} /></Field>
            <Field label="Kâğıt yönü" htmlFor="r-paper"><NativeSelect id="r-paper" value={p.report.paper} onChange={(v) => p.set({ report: { ...p.report, paper: v as 'portrait' | 'landscape' } })} options={{ portrait: 'A4 dikey', landscape: 'A4 yatay' }} /></Field>
          </div>
          <div className="flex items-center gap-4">
            {p.report.logo ? (
              <div className="flex items-center gap-3">
                <img src={p.report.logo} alt="Rapor logosu" className="h-12 max-w-40 rounded border border-line bg-white object-contain p-1" />
                <Button size="sm" variant="ghost" icon={<Trash2 />} onClick={() => p.set({ report: { ...p.report, logo: null } })}>Kaldır</Button>
              </div>
            ) : (
              <label>
                <input type="file" accept="image/png,image/jpeg" className="sr-only" onChange={(e) => onLogo(e.target.files?.[0])} />
                <span className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-line-strong px-3 text-sm font-semibold hover:bg-surface-2"><ImagePlus className="size-4" /> Logo ekle (PNG/JPG)</span>
              </label>
            )}
          </div>
        </Block>

        <Block eyebrow="Takip" title="Not şablonları">
          <ul className="space-y-1.5">
            {p.noteSnippets.map((s, i) => (
              <li key={i} className="flex items-center gap-2 rounded-md bg-surface-2/60 px-3 py-2 text-sm">
                <span className="flex-1">{s}</span>
                <button onClick={() => p.set({ noteSnippets: p.noteSnippets.filter((_, j) => j !== i) })} className="text-muted hover:text-critical" aria-label="Şablonu sil"><Trash2 className="size-3.5" /></button>
              </li>
            ))}
          </ul>
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (snippet.trim()) { p.set({ noteSnippets: [...p.noteSnippets, snippet.trim()] }); setSnippet('') } }}>
            <Input value={snippet} onChange={(e) => setSnippet(e.target.value)} placeholder="Yeni not şablonu" />
            <Button type="submit" icon={<Plus />}>Ekle</Button>
          </form>
          <Button size="sm" variant="ghost" icon={<RotateCcw />} onClick={() => p.set({ noteSnippets: DEFAULT_SNIPPETS })}>Varsayılanlara dön</Button>
        </Block>

        <Block eyebrow="Bağlam" title="Bağlam şablonları">
          {!p.contextTemplates.length ? (
            <p className="text-sm text-muted">İnceleme ekranında “Bağlam şablonları → Bu bağlamı şablon olarak kaydet” ile ekleyin.</p>
          ) : (
            <ul className="divide-y divide-line rounded-md border border-line">
              {p.contextTemplates.map((t) => (
                <li key={t.id} className="flex items-center gap-3 px-3 py-2.5 text-sm">
                  <span className="flex-1"><span className="font-semibold">{t.name}</span><span className="ml-2 text-xs text-muted">{institutionType[t.context.institution_type]}</span></span>
                  <button onClick={() => p.set({ contextTemplates: p.contextTemplates.filter((x) => x.id !== t.id) })} className="text-muted hover:text-critical" aria-label={`${t.name} sil`}><Trash2 className="size-3.5" /></button>
                </li>
              ))}
            </ul>
          )}
        </Block>

        <Block eyebrow="Veri" title="Tarayıcıdaki yerel veriler">
          <p className="text-sm text-muted">Taslaklar, değerlendirme notları ve tercihler bu tarayıcıda tutulur. Kayıtlı incelemeler etkilenmez.</p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="danger-ghost"
              icon={<Trash2 />}
              onClick={async () => {
                await idbClear().catch(() => {})
                toast.success('Taslaklar ve değerlendirme notları temizlendi')
              }}
            >
              Taslakları temizle
            </Button>
            <Button
              variant="ghost"
              icon={<RotateCcw />}
              onClick={() => {
                localStorage.removeItem('masa.prefs')
                location.reload()
              }}
            >
              Tercihleri sıfırla
            </Button>
          </div>
        </Block>
      </div>
    </Page>
  )
}
