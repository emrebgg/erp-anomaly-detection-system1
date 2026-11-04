import { useState } from 'react'

import { PageHeader } from '@/components/layout/app-shell'
import { LiteratureResults } from '@/components/literature-results'
import { BenchmarkControls } from '@/components/benchmark-controls'
import { ProspectiveResults } from '@/components/prospective-results'
import { DomainResults } from '@/components/domain-results'
import { RepeatResults } from '@/components/repeat-results'
import { MatchedRepeat } from '@/components/matched-repeat'
import { LearnerResults } from '@/components/learner-results'
import { FinrcaResults } from '@/components/finrca-results'
import { DatasetReadiness } from '@/components/dataset-readiness'
import { PortableInvoiceResults } from '@/components/portable-invoice-results'
import { JointFinanceResults } from '@/components/joint-finance-results'
import { JointFinanceV2Results } from '@/components/joint-finance-v2-results'
import { CartelGroupedResults, FinrcaDiscoveryResults, JointFinanceV3Results } from '@/components/research-upgrades'
import { ResearchPhase2Results } from '@/components/research-phase2'
import { Loadable, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

type Metric = { average_precision: number; roc_auc: number }
type Summary = { dataset: string; mode: string; mean_metrics: Record<string, Metric>; primary_ap_delta_pp: number }
type Benchmark = { summary: Summary[]; runs: { dataset: string; mode: string; seed: number; audit: { test_rows: number; test_positives: number; train_test_shared_input_groups: number }; metrics: Record<string, Metric & { top_5pct: { precision: number; recall: number } }> }[] }
type Award = { id: string; buyer: string; title: string; award_amount: number; currency: string; peer_count: number; peer_median_award_amount: number; source_url: string }
type Hospital = { report: { total_api_releases: number; valid_unique_active_awards: number; scorable_awards: number; candidate_count: number; source: { pagination_complete: boolean } }; candidates: Award[] }
type TextMetric = { documents: number; precision_micro: number; recall_micro: number; f1_micro: number; f1_macro: number; subset_accuracy: number; per_label: Record<string, { positives: number; tp: number; fp: number; fn: number; f1: number }> }
type TextReport = { primary_micro_f1_delta_pp: number; test: Record<string, TextMetric> }
const METHODS: Record<string, string> = { isolation_forest: 'Isolation Forest', knn: 'kNN', lof: 'LOF', rank_mean: 'Sabit birleşim' }
const percent = (value: number) => formatPercent(value, 2)
const money = (value: number) => new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 }).format(value)

export function ResearchComparisonPage() {
  const benchmark = useApi<Benchmark>('/api/research/general-benchmark')
  const hospital = useApi<Hospital>('/api/research/hospital-procurement')
  const textStudy = useApi<TextReport>('/api/research/bidcorpus')
  const [mode, setMode] = useState('group_holdout')
  return <main className="mx-auto flex w-full min-w-0 max-w-6xl flex-col gap-5 p-4 md:p-7">
    <PageHeader title="Veri setleriyle karşılaştırma" description="Güncel fatura modeli, bağımsız eşik/test verileri ve önceki deneyler. Alarmı açarak modelin kullandığı girdileri inceleyin." />
    <a className="rounded-lg border p-4 text-sm underline" href="/satis-denetimi">Etiketli satış denetimi · satış temsilcilerinin miktar ve tutar raporlarında yeni alan testi</a>
    <DatasetReadiness />
    <ResearchPhase2Results />
    <CartelGroupedResults />
    <JointFinanceV3Results />
    <FinrcaDiscoveryResults />
    <JointFinanceV2Results />
    <JointFinanceResults />
    <PortableInvoiceResults />
    <FinrcaResults />
    <LearnerResults />
    <details className="rounded-lg border p-4">
      <summary className="cursor-pointer text-sm font-medium">Önceki tekrar deneyleri · sonuçlar ve açıklamalar</summary>
      <div className="mt-4 space-y-5"><MatchedRepeat /><RepeatResults /></div>
    </details>
    <DomainResults />
    <ProspectiveResults />
    <BenchmarkControls />
    <LiteratureResults />
    <Section title="Etiketli gerçek ihale belgeleri · BidCorpus" description="Brezilya kamu ihalelerinin yeterlilik metinleri. Uzman etiketli yedi risk işareti; 1.454 eğitim, 182 doğrulama, 182 test belgesi.">
      <Loadable state={{ ...textStudy, data: textStudy.error ? undefined : textStudy.data }}>{data => <div className="flex flex-col gap-4">
        <p className="text-sm">Bu bölüm etiketli öğrenmedir. Kelime tabanlı TF-IDF temel modeli ile kelime + karakter tabanlı model aynı testte karşılaştırılır. Her modelin eşiği yalnız doğrulamada seçildi.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[36rem] text-left text-sm"><caption className="mb-2 text-left font-medium">Yayımlanan HF bölümü · 182 test belgesi · micro ölçümler</caption><thead><tr>{['Model', 'Precision', 'Recall', 'F1 micro', 'F1 macro'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(data.test).map(([name, m]) => <tr key={name}><th className="p-2 font-medium">{name === 'word_tfidf' ? 'Kelime temel modeli' : 'Kelime + karakter'}</th><td className="p-2">{percent(m.precision_micro)}</td><td className="p-2">{percent(m.recall_micro)}</td><td className="p-2">{percent(m.f1_micro)}</td><td className="p-2">{percent(m.f1_macro)}</td></tr>)}</tbody></table></div>
        <Alert><AlertTitle>Risk işareti etiketi, kesinleşmiş hile etiketi değildir</AlertTitle><AlertDescription>Makaledeki JurisBERT F1 %92,93 değeri beş kat ortalamasıdır; bu tek test bölümüyle doğrudan karşılaştırılmaz. İki yöntemden testte iyi olanı sonradan ana model seçmiyoruz. Bazı risk türlerinde yalnız 2–5 pozitif test örneği var.</AlertDescription></Alert>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Risk türleri ve kaçırılan etiketler</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[32rem] text-left text-sm"><caption className="mb-2 text-left">Kelime + karakter · tür başına kaynak etiketleri</caption><thead><tr>{['Kaynak etiketi', 'Pozitif', 'TP', 'FP', 'FN', 'F1'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(data.test.word_char_tfidf.per_label).map(([name, m]) => <tr key={name}><th className="p-2 font-normal">{name}</th><td className="p-2">{m.positives}</td><td className="p-2">{m.tp}</td><td className="p-2">{m.fp}</td><td className="p-2">{m.fn}</td><td className="p-2">{percent(m.f1)}</td></tr>)}</tbody></table></div></details>
        <div className="flex flex-wrap gap-4 text-sm"><a className="underline" href="https://huggingface.co/datasets/tcepi/bidCorpus" target="_blank" rel="noreferrer">Yayıncı verisi</a><a className="underline" href="/api/research/bidcorpus" download="bidcorpus-rapor.json">Deney raporu</a></div>
      </div>}</Loadable>
    </Section>
    <Section title="Etiketleri gizleyerek öğrenme" description="Beş ADBench veri seti · üç tekrar · eğitimde sıfır etiket. AP sıralama kalitesidir; accuracy veya doğrudan recall değildir.">
      <Loadable state={{ ...benchmark, data: benchmark.error ? undefined : benchmark.data }}>{data => <div className="flex flex-col gap-4">
        <Alert><AlertTitle>Yeniden çalıştırılan temel modellerle karşılaştırma</AlertTitle><AlertDescription>Makaledeki en iyi sonucu geçtiğimiz iddia edilmiyor. Aynı bölümlerde dört yöntem birlikte çalıştırıldı. Sağlık veri setlerinin etiketleri hastalık/anomali sınıflarıdır; hastane satın alma hilesi etiketi değildir.</AlertDescription></Alert>
        <div className="flex flex-wrap gap-2" aria-label="Veri ayırma yöntemi">
          <Button variant={mode === 'group_holdout' ? 'default' : 'outline'} onClick={() => setMode('group_holdout')} aria-pressed={mode === 'group_holdout'}>Tekrar grupları ayrı</Button>
          <Button variant={mode === 'adbench_style' ? 'default' : 'outline'} onClick={() => setMode('adbench_style')} aria-pressed={mode === 'adbench_style'}>ADBench tarzı ayrım</Button>
        </div>
        <p className="text-sm text-muted-foreground">%70 eğitim / %30 test, en çok 10.000 satır. Ölçekleme yalnız eğitimden öğrenilir. Birleşim üç modelin eğitim referanslarına göre sıralarının eşit ortalamasıdır; testten kazanan model seçilmez.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[38rem] text-left text-sm"><caption className="mb-3 text-left font-medium">Üç tekrar ortalaması · Average Precision (AP)</caption><thead><tr><th className="p-2">Veri seti</th>{Object.entries(METHODS).map(([key, name]) => <th className="p-2" key={key}>{name}</th>)}<th className="p-2">Birleşim − IF</th></tr></thead><tbody className="divide-y">{data.summary.filter(row => row.mode === mode).map(row => <tr key={row.dataset}><th scope="row" className="p-2 font-medium">{row.dataset}</th>{Object.keys(METHODS).map(method => <td className="p-2 tabular-nums" key={method}>{percent(row.mean_metrics[method].average_precision)}</td>)}<td className="p-2 tabular-nums">{row.primary_ap_delta_pp > 0 ? '+' : ''}{row.primary_ap_delta_pp.toFixed(2)} puan</td></tr>)}</tbody></table></div>
        <p className="text-sm text-muted-foreground">Olumlu ve olumsuz sonuçların tamamı gösterilir. Üç tekrar kısmen aynı kayıtları içerir; bağımsız örnekler veya istatistiksel üstünlük kanıtı değildir.</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Tekrarlar ve %5 inceleme bütçesi</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[42rem] text-left text-sm"><caption className="mb-2 text-left">Birleşik model · en yüksek skorlu %5. Bütçe etiket oranından belirlenmez.</caption><thead><tr>{['Veri', 'Tohum', 'Test / pozitif', 'Ortak girdi grubu', 'Precision@%5', 'Recall@%5'].map(label => <th className="p-2" key={label}>{label}</th>)}</tr></thead><tbody className="divide-y">{data.runs.filter(row => row.mode === mode).map(row => <tr key={`${row.dataset}-${row.seed}`}><th className="p-2 font-normal">{row.dataset}</th><td className="p-2">{row.seed}</td><td className="p-2">{formatInteger(row.audit.test_rows)} / {row.audit.test_positives}</td><td className="p-2">{row.audit.train_test_shared_input_groups}</td><td className="p-2">{percent(row.metrics.rank_mean.top_5pct.precision)}</td><td className="p-2">{percent(row.metrics.rank_mean.top_5pct.recall)}</td></tr>)}</tbody></table></div><p className="mt-3 text-sm text-muted-foreground">Bunlar toplu inceleme kuyruğunun ölçümleridir; canlı sistem için doğrulanmış bir karar eşiği değildir. Test etiketleri yalnız ölçüm için açılır.</p></details>
        <div className="flex flex-wrap gap-4 text-sm"><a href="https://github.com/Minqi824/ADBench" target="_blank" rel="noreferrer" className="underline">ADBench kaynağı</a><a href="/api/research/general-benchmark" download="genel-karsilastirma.json" className="underline">Bütün sonuçları indir</a></div>
      </div>}</Loadable>
    </Section>
    <Section title="Gerçek NHS / hastane satın alma duyuruları" description="Contracts Finder · Ocak 2025’te yayımlanan ihale sonuç duyuruları. Gerçek kamu alımı kayıtları; anomali etiketi yok.">
      <Loadable state={{ ...hospital, data: hospital.error ? undefined : hospital.data }}>{({ report, candidates }) => <div className="flex flex-col gap-4">
        <div className="grid gap-3 sm:grid-cols-3"><StatTile label="Geçerli sözleşme" value={formatInteger(report.valid_unique_active_awards)} hint={`${formatInteger(report.total_api_releases)} duyuru içindeki NHS/hastane grubu`} /><StatTile label="Yeterli benzer kaydı olan" value={formatInteger(report.scorable_awards)} hint="Aynı para birimi, CPV bölümü ve alım yöntemi; en az 20 kayıt" /><StatTile label="İnceleme adayı" value={formatInteger(report.candidate_count)} hint="Precision / recall: bilinmiyor" /></div>
        <Alert><AlertTitle>İnceleme adayı, doğrulanmış hile değildir</AlertTitle><AlertDescription>Olağandışı toplam sözleşme tutarı incelenir; ürün birim fiyatı veya fazla ödeme ölçülmez. Sözleşme büyüklüğü ve kapsamı farkı sonucu açıklayabilir. Kaynak hastane ERP logu veya ödenmiş fatura değildir; NHS merkez birimleri de kapsamdadır.</AlertDescription></Alert>
        {!report.source.pagination_complete && <p className="text-sm font-medium">İndirme sayfa sınırında durdu; pencerenin tüm kayıtları kapsanmıyor.</p>}
        {candidates.map(row => <article className="rounded-lg border p-4 text-sm" key={row.id}><h3 className="font-medium">{row.title}</h3><p className="mt-1 text-muted-foreground">{row.buyer}</p><dl className="mt-3 grid gap-2 sm:grid-cols-3"><div><dt className="text-muted-foreground">Toplam sözleşme tutarı</dt><dd>{money(row.award_amount)} {row.currency}</dd></div><div><dt className="text-muted-foreground">Benzer grup medyanı</dt><dd>{money(row.peer_median_award_amount)} {row.currency}</dd></div><div><dt className="text-muted-foreground">Benzer kayıt</dt><dd>{row.peer_count}</dd></div></dl><p className="mt-3">Etiket: bilinmiyor · Tutar farkı tek başına uygunsuzluk kanıtı değildir.</p><a className="mt-2 inline-block underline" href={row.source_url} target="_blank" rel="noreferrer">Resmî kaynak kaydını aç</a></article>)}
        <a className="text-sm underline" href="/api/research/hospital-procurement" download="hastane-satin-alma-pilotu.json">Kaynak ve kapsam raporunu indir</a>
      </div>}</Loadable>
    </Section>
  </main>
}
