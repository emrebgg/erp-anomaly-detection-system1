import { useState } from 'react'

import { Loadable, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'

type Metric = { average_precision: number; precision: number; recall: number; f1: number; review_fraction?: number }
type Operating = Metric & { threshold: number; tp: number; fp: number; fn: number; tn: number }
type Summary = { dataset: string; mean_metrics: Record<'fixed' | 'calibrated', Record<string, Metric>>; strongest_default: string; delta_vs_strongest_default_pp: number }
type Run = { dataset: string; seed: number; chosen: string; audit: { fit_rows: number; calibration_rows: number; test_rows: number; test_positives: number }; calibrated: Record<string, Operating> }
type Report = { version: string; primary_method: string; success_gate_passed: boolean; macro_delta_pp: number; macro_bootstrap: { lower_pp: number; upper_pp: number }; summary: Summary[]; runs: Run[] }
const NAMES: Record<string, string> = { cat: 'Sabit CatBoost', lgb: 'Sabit LightGBM', extra: 'Sabit ExtraTrees', svm: 'Sabit SVM', selected_single: 'Eğitimde seçilen tek model', mean: 'Sabit ortalama', stack: 'Sabit stacking' }
const label = (key: string) => NAMES[key] || key.replace('default_', 'Varsayılan ')
const pct = (value: number) => formatPercent(value, 2)
const pp = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(2)}`

export function ProspectiveResults() {
  const request = useApi<Report>('/api/research/prospective-benchmark')
  const mismatch = request.data && request.data.version !== 'adbench_prospective_v1'
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Yeni kaynak raporu beklenen deney sürümüyle uyuşmuyor.') : request.error }
  const [dataset, setDataset] = useState('Ionosphere')
  const [point, setPoint] = useState<'fixed' | 'calibrated'>('calibrated')
  return <Section title="Önceden kullanılmayan dört kaynakta doğrulama" description="Radar, iki rakam görevi ve e-posta özellikleri. Model seçme politikası eski geliştirme kaynaklarında belirlenip yeni testlerden önce kaydedildi.">
    <Loadable state={state}>{report => {
      const selected = report.summary.find(row => row.dataset === dataset)!
      return <div className="flex flex-col gap-4">
        <Alert><AlertTitle>{report.success_gate_passed ? 'Önceden belirlenen kontrol eşiği sağlandı' : 'Önceden belirlenen kontrol eşiği sağlanmadı'}</AlertTitle><AlertDescription>Dört görevin eşit ağırlıklı AP farkı {pp(report.macro_delta_pp)} puan; koşullu %95 aralık {pp(report.macro_bootstrap.lower_pp)} … {pp(report.macro_bootstrap.upper_pp)}. Ölçüt: en güçlü yeniden çalıştırılan varsayılana göre ortalama en az 1 puan, her görevde olumlu fark ve aralık alt ucu sıfırdan büyük. Bütün sonuçlar korunur.</AlertDescription></Alert>
        <p className="text-sm">Ana yöntem, yalnız eğitimdeki beş grup katının AP’siyle dört sabit üye arasından seçilen tek modeldir. Testte en yüksek çıkan ortalama veya stacking sonradan ana yöntem yapılmadı. Precision ve recall eşikleri ayrı doğrulamada seçildi; testte %90 recall garantisi yoktur.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm" aria-label="Yeni kaynak doğrulama sonuçları"><caption className="mb-2 text-left">Aynı test kayıtlarında üç eğitim tohumu ortalaması · AP, precision ve recall farklı ölçümlerdir.</caption><thead><tr>{['Veri', 'En güçlü varsayılan AP', 'Ana yöntem AP', 'AP farkı', 'Precision', 'Recall', 'İncelenen oran'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.summary.map(row => { const m = row.mean_metrics.calibrated.selected_single; return <tr key={row.dataset}><th scope="row" className="p-2 font-medium">{row.dataset}</th><td className="p-2">{label(row.strongest_default)} · {pct(row.mean_metrics.fixed[row.strongest_default].average_precision)}</td><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pp(row.delta_vs_strongest_default_pp)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m.review_fraction!)}</td></tr> })}</tbody></table></div>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Bütün modeller, karar eşikleri ve tekrarlar</summary><div className="mt-3 flex flex-col gap-4">
          <div className="flex flex-wrap gap-2" aria-label="Yeni kaynak seçimi">{report.summary.map(row => <Button key={row.dataset} variant={dataset === row.dataset ? 'default' : 'outline'} aria-pressed={dataset === row.dataset} onClick={() => setDataset(row.dataset)}>{row.dataset}</Button>)}</div>
          <div className="flex flex-wrap gap-2" aria-label="Yeni kaynak karar eşiği"><Button variant={point === 'calibrated' ? 'default' : 'outline'} aria-pressed={point === 'calibrated'} onClick={() => setPoint('calibrated')}>Doğrulamada seçilen eşik</Button><Button variant={point === 'fixed' ? 'default' : 'outline'} aria-pressed={point === 'fixed'} onClick={() => setPoint('fixed')}>Sabit 0,5</Button></div>
          <div className="overflow-x-auto"><table className="w-full min-w-[36rem] text-left text-sm" aria-label="Yeni kaynak bütün modeller"><caption className="mb-2 text-left">{dataset} · bütün aileler ve sabit birleşimler</caption><thead><tr>{['Yöntem', 'AP', 'Precision', 'Recall', 'F1'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(selected.mean_metrics[point]).map(([name, m]) => <tr key={name}><th className="p-2 font-medium">{label(name)}</th><td className="p-2">{pct(m.average_precision)}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m.f1)}</td></tr>)}</tbody></table></div>
          <div className="overflow-x-auto"><table className="w-full min-w-[42rem] text-left text-sm" aria-label="Yeni kaynak eğitim tohumları"><caption className="mb-2 text-left">Ana yöntem · doğrulamada seçilen eşik. Her tohum aynı test kayıtlarını kullanır; sayılar toplanmaz.</caption><thead><tr>{['Tohum', 'Seçilen üye', 'Eğitim / doğrulama / test', 'Pozitif', 'Eşik', 'TP', 'FP', 'FN'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{report.runs.filter(row => row.dataset === dataset).map(row => { const m = row.calibrated.selected_single; return <tr key={row.seed}><th className="p-2">{row.seed}</th><td className="p-2">{label(row.chosen)}</td><td className="p-2">{row.audit.fit_rows} / {row.audit.calibration_rows} / {row.audit.test_rows}</td><td className="p-2">{row.audit.test_positives}</td><td className="p-2">{m.threshold.toFixed(4)}</td><td className="p-2">{m.tp}</td><td className="p-2">{m.fp}</td><td className="p-2">{m.fn}</td></tr> })}</tbody></table></div>
        </div></details>
        <p className="text-sm text-muted-foreground">Kaynaklar bu sürümde ilk kez değerlendirildi; skorlar açıldıktan sonra artık görülmüş testlerdir. Üç tohum aynı testte eğitim rastlantısını gösterir; bağımsız test veya üç kat kayıt sayısı değildir. Ionosphere küçüktür; iki rakam görevi aynı geniş alandadır. Koşullu aralık yeniden eğitim belirsizliği veya bütün veri setlerine genelleme çıkarımı içermez.</p>
        <p className="text-sm text-muted-foreground">Varsayılanlar aynı eğitim kayıtlarında yeniden çalıştırıldı; makaledeki ayrım ve tarihî kütüphanelerle doğrudan sayı yarışı değildir. Model seçimi ek OOF hesabı kullanır; eşit CPU bütçesi iddiası yoktur. Bunlar tam etiketli genel benchmark sınıflarıdır, şirket hilesi veya etiketsiz öğrenme başarısı değildir.</p>
        <a className="text-sm underline" href="/api/research/prospective-benchmark" download="yeni-kaynak-dogrulamasi.json">Bütün tekrarları, eşikleri ve eğitim maliyetlerini indir</a>
      </div>
    }}</Loadable>
  </Section>
}
