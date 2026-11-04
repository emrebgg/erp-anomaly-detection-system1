import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { PILOT_VERSION, type PilotCatalog } from '@/lib/payables'

export function LegislationPage() {
  const state = useApi<PilotCatalog>('/api/payables-pilot/catalog')
  const mismatch = state.data && (state.data.version !== PILOT_VERSION || state.data.legal_validation !== false)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('Mevzuat kapsamı doğrulanamadı.') : state.error }
  return <div className="flex min-w-0 flex-col gap-5">
    <PageHeader title="Mevzuat kapsamı" description="Satıcı faturası ve ödeme incelemesinde ilk kaynaklar VUK, KDV ve MASAK. Her kaynak için gerekli bilgi ve doğrulama durumu ayrı gösterilir.">
      <Button variant="outline" asChild><Link to="/">Fatura ve ödeme kontrolüne dön</Link></Button>
    </PageHeader>
    <div className="rounded-lg border bg-muted/40 p-4 text-sm leading-relaxed"><p>Satın alma incelemesinde resmî dosyalar ve seçili 4734/Doğrudan Temin Tebliği fıkraları tarihleriyle eşleştirilir; 2025/2026 standart 22/d limitleri ve onay/fiyat araştırması belgeleri kontrol edilir. Kurum kapsamı ve somut işlem belgeleri ayrıca incelenmelidir. VUK kimlik bentlerinin ve mal kabul yönetmeliğinin seçili hükümlerinin tarih dayanakları eklendi; 5018'in 2026 güncel değişiklik zinciri henüz doğrulanmadı. Aşağıdaki VUK/KDV/MASAK planı ayrı doğrulama koşullarını korur.</p><Button className="mt-3" variant="outline" asChild><Link to="/satin-alma-inceleme">Satın alma ve mevzuat incelemesini aç</Link></Button></div>
    <Loadable state={checked} rows={5}>{(catalog) => <>
      <div className="grid gap-4 lg:grid-cols-3">{catalog.legislation.map((item) => <Section key={item.id} title={item.name} description={item.topic}>
        <Badge variant="outline">Hukuki değerlendirme yapılmadı</Badge>
        <p className="mt-4 text-sm font-medium">Kontrol için gerekenler</p>
        <ul className="mt-2 list-disc space-y-2 pl-5 text-sm text-muted-foreground">{item.needed.map((text) => <li key={text}>{text}</li>)}</ul>
        <a className="mt-4 inline-block text-sm underline underline-offset-4" href={item.source_url} target="_blank" rel="noreferrer">Resmi kaynak</a>
      </Section>)}</div>
      <Section title="Kaynak ve işlem tarihi birlikte izlenecek" description="Bir maddeyi göstermek, o maddeye aykırılığın kanıtlandığı anlamına gelmez.">
        <ol className="list-decimal space-y-2 pl-5 text-sm"><li>Belge türü, taraflar ve işlem tarihini belirleme.</li><li>İlgili resmi düzenlemenin yürürlük aralığı ile uygulanabilirliğini doğrulama.</li><li>Bulgu, kaynak kayıt, madde ve eksik bilgiyi birlikte gösterme.</li><li>Kaynak uygunluğunu ve hukuki gerekçeyi uzmanla ayrı değerlendirme.</li></ol>
        <p className="mt-4 text-sm text-muted-foreground">KDV aritmetiğinin tutması doğru vergi oranını kanıtlamaz. MASAK incelemesinden önce işletmenin yükümlü ve sektör statüsü belirlenmelidir; model alarmından otomatik bildirim kararı üretilmez.</p>
      </Section>
      <Section title="Sonraki genişleme" description="İlk fatura–ödeme pilotunun veri ve doğrulama sonuçlarına göre ele alınacak.">
        <div className="flex flex-wrap gap-2">{catalog.later.map((name) => <Badge key={name} variant="secondary">{name === 'KVKK' ? 'KVKK · ihtiyaç halinde' : name}</Badge>)}</div>
      </Section>
    </>}</Loadable>
  </div>
}
