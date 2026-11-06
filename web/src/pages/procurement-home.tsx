import { ArrowRight, Database, FileSearch, FlaskConical } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { isWorkspace, SOURCE_NAMES, type Workspace } from '@/lib/procurement-workspace'
import { THESIS_TITLE } from '@/lib/thesis'

const integer = (v: number) => v.toLocaleString('tr-TR')
const percent = (v: number | null) => v === null ? 'Ölçülmedi' : `%${(v*100).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
const profileName: Record<string, string> = { context_catboost: 'Bağlamlı model', specialist_catboost: 'Kaynağa özel model', rhythm_catboost: 'Geçmiş ritmi eklenen model', base_catboost: 'Temel model', base_hgb: 'Temel HGB', rhythm_hgb: 'Geçmiş ritmi eklenen HGB', retained_v2: 'Korunan V2 finans modeli' }

export function ProcurementHomePage() {
  const state = useApi<Workspace>('/api/procurement-legal/workspace')
  const valid = state.data && isWorkspace(state.data)
  const checked = { ...state, data: valid && !state.error ? state.data : undefined, error: state.error ?? (state.data && !valid ? new Error('Veri ve deney özeti doğrulanamadı.') : undefined) }
  return <div className="mx-auto w-full max-w-6xl space-y-7">
    <PageHeader title={THESIS_TITLE} description="Veri kaynaklarını keşfedin, önceki model sonuçlarını görün ve bir kaydı incelemeye alın.">
      <Button asChild className="bg-teal-800 text-white hover:bg-teal-900 dark:bg-teal-400 dark:text-teal-950"><Link to="/satin-alma-inceleme"><FileSearch />Satın alma incelemesine geç</Link></Button>
    </PageHeader>
    <Loadable state={checked} rows={6}>{data => {
      const bpi = data.datasets.sources.find(s => s.id === 'bpi2019')
      return <div className="space-y-7" data-testid="procurement-home">
        <section aria-labelledby="data-title"><div className="mb-4 flex items-center gap-2"><Database className="size-4 text-teal-800 dark:text-teal-300" aria-hidden /><h2 id="data-title" className="text-base font-semibold">İnceleyebileceğiniz veriler</h2></div>
          <div className="grid gap-4 lg:grid-cols-3">{data.datasets.model_sources.map(s => <div key={s.id} data-testid={`home-data-${s.id}`} className="flex min-w-0 flex-col rounded-xl border bg-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-lg font-semibold">{s.name}</h3><Badge variant="outline">Sentetik</Badge></div>
            <p className="mt-5 text-3xl font-semibold tracking-tight tabular-nums">{s.records === null ? 'Doğrulanamadı' : integer(s.records)}<span className="ml-2 text-sm font-normal text-muted-foreground">{s.unit}</span></p>
            <p className="mt-2 text-sm text-muted-foreground">{s.scope}</p><p className="mt-3 text-xs leading-relaxed text-muted-foreground">{s.test_groups === null ? 'Kilitli deney raporu açılamadı.' : `${s.test_groups} test grubu · V3 deney kaydı. Kurumunuzun gerçek kayıtları değildir.`}</p>
            {s.browsable && <Button asChild variant="outline" className="mt-5 w-full"><Link to={`/veri-kaynaklari?source=${s.id}&view=all`}>{s.name} kayıtlarını aç<ArrowRight /></Link></Button>}
          </div>)}<div data-testid="home-data-bpi" className="flex min-w-0 flex-col rounded-xl border border-teal-200 bg-teal-50/25 p-5 dark:border-teal-900 dark:bg-teal-950/20">
            <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-lg font-semibold">BPI Challenge 2019</h3><Badge variant="outline">Gerçek açık veri</Badge></div>
            <p className="mt-5 text-3xl font-semibold tracking-tight tabular-nums">{bpi?.counts ? integer(bpi.counts.cases) : 'Doğrulanamadı'}<span className="ml-2 text-sm font-normal text-muted-foreground">kalem</span></p>
            {bpi?.counts && <p className="mt-2 text-sm text-muted-foreground">{integer(bpi.counts.purchase_documents)} sipariş · {integer(bpi.counts.events)} olay</p>}
            <p className="mt-3 text-xs leading-relaxed text-muted-foreground">Gerçek satın alma süreci; Türk hastane mevzuatı ihlal etiketi ve ölçülmüş hile başarı oranı yok.</p>
            {bpi?.availability === 'verified' ? <Button asChild variant="outline" className="mt-5 w-full"><Link to="/gercek-veri">Satın alma olaylarını aç<ArrowRight /></Link></Button> : <p className="mt-5 text-xs text-muted-foreground">Yerel dosyanın bütünlüğü doğrulanamadı.</p>}
          </div></div><p className="mt-3 text-xs leading-relaxed text-muted-foreground">Bunlar tam veri kaynaklarıdır. İnceleme ekranındaki çalışma örnekleri küçük gösterimlerdir. Fatura, vaka ve süreç olayı farklı birimlerdir; sayıları tek bir veri toplamında birleştirmiyoruz.</p>
        </section>
        <section aria-labelledby="results-title" className="overflow-hidden rounded-xl border bg-card"><div className="flex flex-wrap items-start justify-between gap-3 border-b p-5"><div><h2 id="results-title" className="text-base font-semibold">Önceki model sonuçlarımız</h2><p className="mt-2 max-w-3xl text-xs leading-relaxed text-muted-foreground">Kilitli V1, V2 ve V3 test raporları. Precision: alarmların doğruluğu. Recall: hedef anomalileri yakalama oranı. Değerler test grupları ve üç eğitim tohumu ortalamasıdır.</p></div><Button asChild size="sm" variant="outline"><Link to="/fatura-odeme">Deney ayrıntıları<ArrowRight /></Link></Button></div>
          <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-sm" data-testid="home-model-results"><thead className="bg-muted/30 text-xs text-muted-foreground"><tr>{['Deney / kaynak', 'Model', 'Test kaydı', 'Precision', 'Recall'].map(h => <th key={h} className="px-5 py-3 font-medium">{h}</th>)}</tr></thead><tbody>{[...data.model_results].reverse().flatMap(report => report.availability === 'verified' ? report.results.map(r => <tr key={`${report.version}-${r.source}`} className="border-t"><th scope="row" className="px-5 py-4 font-medium"><span className="block">{SOURCE_NAMES[r.source]}</span><span className="mt-1 block text-xs text-muted-foreground">{report.version.replace('payables_model_', '').toUpperCase()} · {r.test_groups} test grubu</span></th><td className="px-5 py-4 text-xs">{profileName[r.profile] ?? r.profile}</td><td className="px-5 py-4 tabular-nums">{integer(r.records)}</td><td className="px-5 py-4 font-medium tabular-nums">{percent(r.precision)}</td><td className="px-5 py-4 font-medium tabular-nums">{percent(r.recall)}</td></tr>) : [<tr key={report.version} className="border-t"><td colSpan={5} className="px-5 py-4 text-sm text-muted-foreground">{report.version.replace('payables_model_', '').toUpperCase()} raporu doğrulanamadı; önceki sayılar gösterilmiyor.</td></tr>])}</tbody></table></div>
          <p className="border-t p-5 text-xs leading-relaxed text-muted-foreground">Sürümler farklı test gruplarında değerlendirildi; bu tablo tek başına gelişim veya üstünlük kanıtı değildir. Bu deney adayları üretime terfi ettirilmedi. Sentetik test sonucu, gerçek hastane başarısı ya da hukuki ihlal doğruluğu değildir.</p>
        </section>
        <section className="grid gap-4 md:grid-cols-2"><div className="rounded-xl border p-5"><h2 className="font-semibold">Mevzuat ve belge incelemesi</h2><p className="mt-2 text-sm leading-relaxed text-muted-foreground">{data.legal.documents !== null ? `${data.legal.documents} resmî dosya ve ${data.legal.excerpts} seçili metin parçası.` : 'Mevzuat paketi doğrulanamadı.'} {data.legal.developer_scenarios !== null ? `${data.legal.developer_scenarios} geliştirici senaryosu kontrol ediliyor.` : ''} Uzman tarafından hukuki başarı ölçümü henüz yapılmadı.</p><Link className="mt-4 inline-flex items-center gap-2 text-sm font-medium underline underline-offset-4" to="/satin-alma-inceleme">Kendi dosyanızı inceleyin<ArrowRight className="size-4" /></Link></div><div className="rounded-xl border p-5"><div className="flex items-center gap-2"><FlaskConical className="size-4" aria-hidden /><h2 className="font-semibold">Diğer araştırma sonuçları</h2></div><p className="mt-2 text-sm leading-relaxed text-muted-foreground">Ortak finans modelleri, kaynaklar arası aktarım ve gerçek satın alma deneylerinin ayrıntılarına ulaşın.</p><Link className="mt-4 inline-flex items-center gap-2 text-sm font-medium underline underline-offset-4" to="/karsilastirmalar">Araştırmaları karşılaştırın<ArrowRight className="size-4" /></Link></div></section>
      </div>
    }}</Loadable>
  </div>
}
