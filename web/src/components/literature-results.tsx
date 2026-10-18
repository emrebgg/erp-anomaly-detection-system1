import { useState } from 'react'

import { Loadable, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'

type Metric = { average_precision: number; roc_auc: number; precision: number; recall: number; f1: number }
type Summary = { dataset: string; mode: string; mean_metrics: Record<string, Metric>; strongest_reproduced_baseline: string; delta_vs_strongest_reproduced_pp: number; published_best_ap: number | null; delta_vs_published_best_pp: number | null; bootstrap: { lower_pp: number; upper_pp: number } }
type Report = { version: string; success_gate_passed: boolean; primary_method: string; summary: Summary[]; published_comparison: { source: string }; runs: { dataset: string; mode: string; seed: number; audit: { train_rows: number; test_rows: number; test_positives: number; train_test_shared_input_groups: number }; metrics: Record<string, Metric> }[] }
const pct = (value: number) => formatPercent(value, 2)
const points = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(2)} puan`

export function LiteratureResults() {
  const request = useApi<Report>('/api/research/literature-benchmark')
  const mismatch = request.data && request.data.version !== 'adbench_supervised_literature_v1'
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Literatür raporu beklenen deney sürümüyle uyuşmuyor.') : request.error }
  const [mode, setMode] = useState('adbench_style')
  return <Section title="Literatür hedefi · genel anomali veri setleri" description="ADBench 2022, Tablo D19 · tüm yöntemler eğitim etiketlerini kullanır. Birincil hedef fault; PageBlocks ve Wilt ek kontrollerdir.">
    <Loadable state={state}>{report => {
      const primary = report.summary.find(row => row.dataset === 'fault' && row.mode === 'adbench_style')!
      const selected = report.summary.filter(row => row.mode === mode)
      return <div className="flex flex-col gap-4">
        <div className="grid gap-3 sm:grid-cols-3"><StatTile label="Makalede fault · en yüksek AP" value={pct(primary.published_best_ap!)} hint="Yuvarlanmış yayın değeri · 16 yöntem arasında" /><StatTile label="Yeniden çalıştırılan en iyi temel model" value={pct(primary.mean_metrics[primary.strongest_reproduced_baseline].average_precision)} hint={`${primary.strongest_reproduced_baseline} · aynı satırlar / üç tekrar`} /><StatTile label="Birleşik model · fault AP" value={pct(primary.mean_metrics.crossfit_stack.average_precision)} hint={`${points(primary.delta_vs_strongest_reproduced_pp)} · en güçlü temel modele göre`} /></div>
        <Alert><AlertTitle>{report.success_gate_passed ? 'Önceden belirlenen birincil karşılaştırma eşiği sağlandı' : 'Önceden belirlenen birincil karşılaştırma eşiği sağlanmadı'}</AlertTitle><AlertDescription>Ölçüt: fault üzerinde en güçlü yeniden çalıştırılan modele göre en az 1 AP puanı artış, üç tohumda olumlu fark ve eşleştirilmiş grup bootstrap aralığının alt ucunun sıfırdan büyük olması. Sonuçlara göre yöntem veya hedef veri seti değiştirilmedi.</AlertDescription></Alert>
        <div className="flex flex-wrap gap-2" aria-label="Literatür ayrım yöntemi"><Button variant={mode === 'adbench_style' ? 'default' : 'outline'} aria-pressed={mode === 'adbench_style'} onClick={() => setMode('adbench_style')}>Yayıncı prosedürü</Button><Button variant={mode === 'group_holdout' ? 'default' : 'outline'} aria-pressed={mode === 'group_holdout'} onClick={() => setMode('group_holdout')}>Tekrar grupları kontrolü</Button></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[43rem] text-left text-sm"><caption className="mb-2 text-left font-medium">AP · üç tekrar ortalaması. AP, accuracy veya recall değildir.</caption><thead><tr>{['Veri', 'Makalede en iyi', 'Yeniden çalıştırılan', 'Birleşik model', 'Fark', '%95 koşullu aralık'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{selected.map(row => <tr key={row.dataset}><th className="p-2 font-medium">{row.dataset}</th><td className="p-2">{row.published_best_ap == null ? 'Ayrım farklı' : pct(row.published_best_ap)}</td><td className="p-2">{row.strongest_reproduced_baseline} · {pct(row.mean_metrics[row.strongest_reproduced_baseline].average_precision)}</td><td className="p-2">{pct(row.mean_metrics.crossfit_stack.average_precision)}</td><td className="p-2">{points(row.delta_vs_strongest_reproduced_pp)}</td><td className="p-2">{row.bootstrap.lower_pp.toFixed(2)} … {row.bootstrap.upper_pp.toFixed(2)} puan</td></tr>)}</tbody></table></div>
        <p className="text-sm text-muted-foreground">Standart stacking: CatBoost, LightGBM, ExtraTrees ve SVM’nin grup ayrımlı eğitim dışı tahminlerini lojistik regresyon birleştirir. Yeni bir algoritma icadı veya bütün literatüre üstünlük iddiası yoktur. Tek temel modele göre daha çok eğitim hesabı kullanır.</p>
        <p className="text-sm text-muted-foreground">fault kaynağındaki pozitif etiket, çelik levhanın Other_Faults kusur türüdür; negatifler diğer altı kusur türüdür. Sağlam/kusurlu levha veya satın alma usulsüzlüğü ayrımı değildir. Kaynak etiketleri UCI dosyasıyla doğrudan eşleştirildi.</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Bütün temel modeller ve sabit %50 karar eşiği</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[36rem] text-left text-sm"><caption className="mb-2 text-left">Yöntem ve veri başına üç tekrar ortalaması</caption><thead><tr>{['Veri', 'Yöntem', 'AP', 'ROC-AUC', 'Precision', 'Recall'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{selected.flatMap(row => Object.entries(row.mean_metrics).map(([name, m]) => <tr key={`${row.dataset}-${name}`}><th className="p-2 font-normal">{row.dataset}</th><td className="p-2">{name}</td><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pct(m.roc_auc)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td></tr>))}</tbody></table></div></details>
        <p className="text-sm text-muted-foreground">Yayın sayıları farklı kütüphane sürümlerine aittir; tarihî model tahminleri mevcut olmadığından makale ile eşleştirilmiş test yapılamaz. Bootstrap, eğitilmiş modeller sabitken aynı girdi gruplarını ortak örnekler; yeniden eğitim belirsizliğini kapsamaz. Ek veri setleri keşifsel sonuçlardır. Bu çalışma etiketsiz öğrenme, ERP hilesi veya hastane başarısı olarak sunulamaz.</p>
        <div className="flex flex-wrap gap-4 text-sm"><a className="underline" href={report.published_comparison.source} target="_blank" rel="noreferrer">Makale · Tablo D19</a><a className="underline" href="/api/research/literature-benchmark" download="literatur-karsilastirmasi.json">Bütün sonuçları indir</a></div>
      </div>
    }}</Loadable>
  </Section>
}
