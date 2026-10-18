import { useState } from 'react'

import { Loadable, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'

type Metric = { average_precision: number; precision: number; recall: number; f1: number; review_fraction?: number }
type Budget = { base_fits: number; meta_fits: number; fit_predict_seconds: number }
type Comparison = { delta_pp: number; bootstrap: { lower_pp: number; upper_pp: number } }
type Summary = { dataset: string; mean_metrics: Record<'fixed' | 'calibrated', Record<string, Metric>>; mean_budgets: Record<string, Budget>; stack_comparisons: Record<string, Comparison> }
type Operating = Metric & { threshold: number; tp: number; fp: number; fn: number; tn: number }
type Run = { dataset: string; seed: number; audit: { fit_rows: number; calibration_rows: number; test_rows: number; test_positives: number }; calibrated: Record<string, Operating> }
type Report = { version: string; summary: Summary[]; runs: Run[] }
const LABELS: Record<string, string> = { cat: 'Sabit CatBoost', lgb: 'Sabit LightGBM', extra: 'Sabit ExtraTrees', svm: 'Sabit SVM', selected_member: 'Eğitimde seçilen tek üye', tuned_cat: 'Ayarlanmış CatBoost', tuned_lgb: 'Ayarlanmış LightGBM', tuned_best: 'Eğitimde seçilen ayarlanmış model', mean: 'Aynı dört üyenin ortalaması', stack: 'Aynı dört üyenin stacking modeli' }
const pct = (value: number) => formatPercent(value, 2)
const pp = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(2)}`

export function BenchmarkControls() {
  const request = useApi<Report>('/api/research/benchmark-controls')
  const mismatch = request.data && request.data.version !== 'adbench_controls_v1'
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Kontrol raporu beklenen deney sürümüyle uyuşmuyor.') : request.error }
  const [dataset, setDataset] = useState('fault')
  const [point, setPoint] = useState<'fixed' | 'calibrated'>('calibrated')
  return <Section title="Güçlü modeller ve birleşimin katkısı" description="Üç veri seti · üç tekrar · aynı alt modellerle ablation · eğitimde ayarlanan iki güçlü kontrol. Bu bölüm geliştirme deneyidir.">
    <Loadable state={state}>{report => {
      const row = report.summary.find(s => s.dataset === dataset)!
      const single = row.stack_comparisons.selected_member
      return <div className="flex flex-col gap-4">
        <Alert><AlertTitle>{single.bootstrap.lower_pp > 0 ? 'Tek üyeye karşı olumlu fark; bağımsız doğrulama gerekli' : 'Tek üyeye karşı net üstünlük gösterilmedi'}</AlertTitle><AlertDescription>Eğitimde seçilen tek üye AP {pct(row.mean_metrics.fixed.selected_member.average_precision)}, stacking AP {pct(row.mean_metrics.fixed.stack.average_precision)}. Fark {pp(single.delta_pp)} AP puanı; koşullu aralık {pp(single.bootstrap.lower_pp)} … {pp(single.bootstrap.upper_pp)}. Stacking’in ayarlanmış aileyi geçmesi, bütün güçlü tek modelleri geçtiği anlamına gelmez.</AlertDescription></Alert>
        <Alert><AlertTitle>Karar eşiği doğrulamada seçildi; test recall garantisi yok</AlertTitle><AlertDescription>Model eğitimi, eşik doğrulaması ve test farklı girdi gruplarıdır. Varsayılan görünüm, yalnız doğrulamada en az %90 recall sağlayan eşikleri kullanır. Precision, recall ve inceleme yükünü birlikte okuyun. AP eşik değişiminden etkilenmez.</AlertDescription></Alert>
        <div className="flex flex-wrap gap-2" aria-label="Kontrol veri seti">{report.summary.map(s => <Button key={s.dataset} variant={dataset === s.dataset ? 'default' : 'outline'} aria-pressed={dataset === s.dataset} onClick={() => setDataset(s.dataset)}>{s.dataset}</Button>)}</div>
        <div className="flex flex-wrap gap-2" aria-label="Kontrol karar eşiği"><Button variant={point === 'calibrated' ? 'default' : 'outline'} aria-pressed={point === 'calibrated'} onClick={() => setPoint('calibrated')}>Doğrulamada %90 recall hedefi</Button><Button variant={point === 'fixed' ? 'default' : 'outline'} aria-pressed={point === 'fixed'} onClick={() => setPoint('fixed')}>Sabit %50 eşik</Button></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm" aria-label="Model katkısı sonuçları"><caption className="mb-2 text-left">{dataset} · üç tekrarın ortalaması · yüksek recall, yanlış alarm ve maliyet</caption><thead><tr>{['Yöntem', 'AP', 'Precision', 'Recall', 'F1', 'İncelenen oran', 'Temel + meta fit', 'Süre'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(row.mean_metrics[point]).map(([method, m]) => <tr key={method}><th scope="row" className="p-2 font-medium">{LABELS[method]}</th><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m.f1)}</td><td className="p-2">{m.review_fraction == null ? 'Raporda' : pct(m.review_fraction)}</td><td className="p-2">{row.mean_budgets[method].base_fits} + {row.mean_budgets[method].meta_fits}</td><td className="p-2">{row.mean_budgets[method].fit_predict_seconds.toFixed(1)} sn</td></tr>)}</tbody></table></div>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Stacking katkısı ve belirsizlik</summary><ul className="mt-3 space-y-2 text-sm">{Object.entries(row.stack_comparisons).map(([method, c]) => <li key={method}>{LABELS[method]} karşısında {pp(c.delta_pp)} AP puanı; %95 koşullu aralık {pp(c.bootstrap.lower_pp)} … {pp(c.bootstrap.upper_pp)}.</li>)}</ul><p className="mt-3 text-sm text-muted-foreground">Aralıklar eğitilmiş modeller sabitken kaynak gruplarını örnekler. Yeniden eğitim belirsizliği ve çoklu karşılaştırma düzeltmesi yoktur; pozitif fark tek başına bağımsız üstünlük kanıtı değildir.</p></details>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Tekrar başına yakalananlar, kaçırmalar ve yanlış alarmlar</summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm"><caption className="mb-2 text-left">Stacking · doğrulamada seçilen eşik · test bölümleri kısmen örtüşür, kayıt sayıları toplanmaz.</caption><thead><tr>{['Tohum', 'Eğitim / doğrulama / test', 'Pozitif', 'Eşik', 'TP', 'FP', 'FN', 'Precision', 'Recall'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.runs.filter(r => r.dataset === dataset).map(r => { const m = r.calibrated.stack; return <tr key={r.seed}><th className="p-2">{r.seed}</th><td className="p-2">{r.audit.fit_rows} / {r.audit.calibration_rows} / {r.audit.test_rows}</td><td className="p-2">{r.audit.test_positives}</td><td className="p-2">{m.threshold.toFixed(4)}</td><td className="p-2">{m.tp}</td><td className="p-2">{m.fp}</td><td className="p-2">{m.fn}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td></tr> })}</tbody></table></div></details>
        <p className="text-sm text-muted-foreground">Her ayarlanmış aile 21 temel fit; tavan 24. Stacking 24 temel + 1 meta fit; iki ayarlanmış aile arasında seçim 42 temel fit. Bu eşit CPU/duvar saati bütçesi değildir. Süreler eğitim ve iç tahminleri kapsar; ortak fitler gerçek çalışmada yeniden yapılmadı. SVM’nin dahili probability fitleri sayıya dahil değildir.</p>
        <p className="text-sm text-muted-foreground">Sabit üyenin 6 fiti, ortak OOF denetimindeki 5 katı ve tam eğitimini içerir. Tek üye seçimi için gösterilen24 fit, bu ablation akışının dört tam modelini de kapsar; asgari dağıtım maliyeti iddiası değildir.</p>
        <p className="text-sm text-muted-foreground">Bu testler önceki çalışmada görülmüştür. Yaklaşık %56 model eğitimi / %14 eşik doğrulaması / %30 test kullanılır; önceki literatür tablosuyla doğrudan sayı karşılaştırması yapılamaz. Sonuçlar etiketli genel anomali sınıflarıdır; doğrulanmış şirket hilesi veya etiketsiz öğrenme başarısı değildir.</p>
        <a className="text-sm underline" href="/api/research/benchmark-controls" download="model-katkisi-raporu.json">Seçilen aileler, eşikler ve bütün tekrarları indir</a>
      </div>
    }}</Loadable>
  </Section>
}
