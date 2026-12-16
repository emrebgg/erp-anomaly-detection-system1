import { useState } from 'react'
import { Plus, Save, Sparkles, Trash2 } from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, Disclaimer, EmptyState, Field, Input, Kbd, NativeSelect, Notice, Skeleton, Stat, Textarea } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Segmented, Switch, Tabs, TabsContent, TabsList, TabsTrigger, Tip } from '@/components/ui/overlay'
import type { Tone } from '@/lib/labels'

const TOKENS = ['bg', 'surface', 'surface-2', 'surface-3', 'ink', 'ink-2', 'muted', 'line', 'line-strong', 'brass', 'brass-strong', 'brass-soft', 'shell', 'critical', 'serious', 'warning', 'good', 'info']
const TONES: Tone[] = ['neutral', 'brass', 'critical', 'serious', 'warning', 'good', 'info']

export default function Showcase() {
  const [sw, setSw] = useState(true)
  const [seg, setSeg] = useState<'a' | 'b' | 'c'>('a')
  return (
    <Page>
      <PageHeader eyebrow="Geliştirme" title="Bileşen vitrini" lead="Token’lar, tipografi ve UI kiti. Bu ekran yalnız geliştirme sunucusunda görünür." />
      <div className="space-y-8">
        <Card className="p-5">
          <p className="eyebrow mb-3">Renk token’ları</p>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            {TOKENS.map((t) => (
              <div key={t}>
                <div className="h-14 rounded-md border border-line" style={{ background: `var(--${t})` }} />
                <p className="mt-1 font-mono text-[0.6875rem] text-muted">--{t}</p>
              </div>
            ))}
          </div>
        </Card>
        <Card className="space-y-3 p-5">
          <p className="eyebrow">Tipografi</p>
          <p className="display text-4xl">Her bulgunun bir dayanağı olsun.</p>
          <p className="text-lg font-bold">Bölüm başlığı · Manrope 700</p>
          <p className="text-sm text-muted">Gövde metni · Manrope 400 · tabular 1.234.567,89</p>
          <p className="font-mono text-xs">JetBrains Mono · 9e36a3e0725dc3f0</p>
        </Card>
        <Card className="space-y-4 p-5">
          <p className="eyebrow">Butonlar</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" icon={<Sparkles />}>Birincil</Button>
            <Button variant="brass" icon={<Save />} shortcut="Ctrl S">Pirinç</Button>
            <Button icon={<Plus />}>İkincil</Button>
            <Button variant="ghost">Hayalet</Button>
            <Button variant="subtle">Sakin</Button>
            <Button variant="danger" icon={<Trash2 />}>Sil</Button>
            <Button variant="danger-ghost">Tehlike</Button>
            <Button variant="link">Bağlantı</Button>
            <Button loading>Yükleniyor</Button>
            <Button disabled>Devre dışı</Button>
          </div>
          <div className="flex flex-wrap gap-2">{TONES.map((t) => <Badge key={t} tone={t} dot>{t}</Badge>)}</div>
          <div className="flex gap-1"><Kbd>Ctrl</Kbd><Kbd>K</Kbd></div>
        </Card>
        <div className="grid gap-6 md:grid-cols-2">
          <Card className="space-y-4 p-5">
            <Field label="Metin alanı" hint="Yardım metni"><Input placeholder="Yazın…" /></Field>
            <Field label="Hatalı alan" error="Bu alan zorunlu."><Input aria-invalid /></Field>
            <Field label="Seçim"><NativeSelect value="a" onChange={() => {}} options={{ a: 'Birinci', b: 'İkinci' }} /></Field>
            <Field label="Uzun metin"><Textarea /></Field>
            <Switch id="sw" checked={sw} onChange={setSw} label="Anahtar" description="Açıklama" />
            <Segmented label="Segment" value={seg} onChange={setSeg} options={[{ value: 'a', label: 'Bir', count: 3 }, { value: 'b', label: 'İki' }, { value: 'c', label: 'Üç' }]} />
            <Tip content="İpucu metni"><Button>Üzerine gelin</Button></Tip>
          </Card>
          <Card>
            <CardHeader eyebrow="Kart" title="Kart başlığı" description="Açıklama" actions={<Button size="sm">Eylem</Button>} />
            <div className="grid grid-cols-3 gap-4 p-5">
              <Stat label="Aday" value={12} tone="serious" />
              <Stat label="Eksik" value={3} tone="warning" />
              <Stat label="Kontrol" value={24} hint="18 işaretsiz" />
            </div>
            <Tabs defaultValue="a" className="px-5 pb-5">
              <TabsList><TabsTrigger value="a" count={4}>Sekme A</TabsTrigger><TabsTrigger value="b">Sekme B</TabsTrigger></TabsList>
              <TabsContent value="a" className="pt-4"><Skeleton className="h-10" /></TabsContent>
              <TabsContent value="b" className="pt-4">B</TabsContent>
            </Tabs>
          </Card>
        </div>
        <div className="grid gap-3">
          <Notice tone="info" title="Bilgi">Bilgilendirme metni.</Notice>
          <Notice tone="warning" title="Uyarı">Uyarı metni.</Notice>
          <Notice tone="critical" title="Hata">Hata metni.</Notice>
          <Notice tone="good" title="Başarılı">İşlem tamamlandı.</Notice>
        </div>
        <Card><EmptyState icon={<Sparkles />} title="Boş durum" description="Tek bir sonraki adım önerir." action={<Button variant="primary">Eylem</Button>} /></Card>
        <Disclaimer />
      </div>
    </Page>
  )
}
