import { useState } from 'react'

import { Loadable, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'

type Metric = { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number; abstentions: number }
type Source = {
  sample: Record<string, Metric>; population_estimates: Record<string, Metric>
  full_population_ml: Metric
  sample_records: number; llm_valid_answers: number; technical_failures: number; llm_abstentions: number; hybrid_routed: number
  changes: { recovered_targets: number; lost_targets: number; removed_false_alarms: number; new_false_alarms: number }
}
type Report = { version: string; run_id: string; provider: string; model: string; status: string; sample_size: number; valid_answers: number; sources: Record<string, Source>; population_exact_llm: boolean; synthetic: boolean; new_blind_test: boolean }
type Reports = { version: string; status: string; reports: Report[] }
const pct = (value: number | null) => value == null ? 'Hesaplanamadı' : formatPercent(value, 2)
const names: Record<string, string> = { ml: 'Makine öğrenmesi · V3', llm: 'Yalnız LLM · kaynak kayıtlarla', hybrid: 'Birleşik sistem · ML + LLM' }
const cell = 'px-3 py-3 text-left text-sm tabular-nums'

function Completed({ reports }: { reports: Report[] }) {
  const [selected, setSelected] = useState(0)
  const [source, setSource] = useState('synb2b')
  const [estimates, setEstimates] = useState(false)
  const report = reports[selected] ?? reports[0]
  const current = report.sources[source]
  if (!current) return <p>Bu veri kaynağı için sonuç bulunamadı.</p>
  const metrics = estimates ? current.population_estimates : current.sample
  return <div className="space-y-4" data-testid="system2-results">
    <div className="flex flex-wrap gap-2"><Badge variant="outline">{report.model}</Badge><Badge variant="outline">{report.provider === 'ollama' ? 'Yerel model' : 'EVREN · ücretsiz API'}</Badge><Badge variant="secondary">Ön deney · sentetik veri</Badge></div>
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="flex flex-col gap-1 text-sm">LLM deneyi<select aria-label="System 2 deneyi" className="rounded-md border bg-background p-2" value={selected} onChange={e => setSelected(Number(e.target.value))}>{reports.map((r, i) => <option key={`${r.run_id}:${r.provider}:${r.model}`} value={i}>{r.model} · {r.run_id}</option>)}</select></label>
      <label className="flex flex-col gap-1 text-sm">Veri kaynağı<select aria-label="System 2 veri kaynağı" className="rounded-md border bg-background p-2" value={source} onChange={e => setSource(e.target.value)}><option value="synb2b">SynB2B · fatura işlem geçmişi</option><option value="finrca">FinRCA · mutabakat vakaları</option></select></label>
    </div>
    <p className="text-sm">{current.sample_records} kayıt üzerinde {current.llm_valid_answers} biçim ve atıf kontrolünü geçen yanıt; bunların {current.llm_abstentions - current.technical_failures} tanesi çekimser. Ayrıca {current.technical_failures} teknik veya yanıt doğrulama hatası var. Birleşik karar için {current.hybrid_routed} kayıt yönlendirildi.</p>
    {report.status === 'failed' && <p role="status" className="rounded-lg border p-3 text-sm">Geçerli LLM yanıtı alınamadı. Bu çalıştırma LLM başarısı olarak yorumlanamaz.</p>}
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={estimates} onChange={e => setEstimates(e.target.checked)} />Örnekleme olasılıklarıyla ağırlıklandırılmış evren tahminini göster</label>
    <div className="overflow-x-auto"><table className="w-full min-w-[42rem]"><caption className="pb-2 text-left text-xs text-muted-foreground">{estimates ? 'Keşif amaçlı evren tahmini; tüm kayıtlarda LLM çalıştırılmadı. Sayımlar tahminidir.' : 'Aynı pilot kayıtlarındaki doğrudan sayımlar. Alarm ve inceleme grupları fazla örneklendi; veri evreninin dağılımı değildir.'}</caption><thead><tr className="border-b">{['Yöntem', 'Precision', 'Recall', 'F1', 'Yanlış alarm', 'Kaçırılan'].map(label => <th className={cell} key={label}>{label}</th>)}</tr></thead><tbody className="divide-y">{['ml', 'llm', 'hybrid'].map(method => <tr key={method}><th scope="row" className={cell}>{names[method]}</th><td className={cell}>{pct(metrics[method].precision)}</td><td className={cell}>{pct(metrics[method].recall)}</td><td className={cell}>{pct(metrics[method].f1)}</td><td className={cell}>{metrics[method].fp.toLocaleString('tr-TR', { maximumFractionDigits: estimates ? 1 : 0 })}</td><td className={cell}>{metrics[method].fn.toLocaleString('tr-TR', { maximumFractionDigits: estimates ? 1 : 0 })}</td></tr>)}</tbody></table></div>
    <p className="text-sm">Birleşik sistemin pilotta ek yakaladığı hedef: {current.changes.recovered_targets}; kaybettiği hedef: {current.changes.lost_targets}; kaldırdığı yanlış alarm: {current.changes.removed_false_alarms}; eklediği yanlış alarm: {current.changes.new_false_alarms}.</p>
    <p className="text-xs text-muted-foreground">Aynı dondurulmuş ML modelinin bu kaynağın tam test evrenindeki kesin sonuçları: precision {pct(current.full_population_ml.precision)}, recall {pct(current.full_population_ml.recall)}. LLM karşılaştırmaları yukarıdaki ortak örneklemde yapılır; ağırlıklı oranlar evren tahminidir.</p>
    <p className="rounded-lg bg-muted p-3 text-xs leading-relaxed text-muted-foreground">LLM, makine öğrenmesi skorunu ve gerçek etiketleri görmeden kaynak kayıtları değerlendirir. Çekimserlik veya teknik hatada birleşik sistem mevcut model kararını korur. Yalnız LLM sütununda çekimserlik alarm yok sayılır; kayıtlar hesaplamadan çıkarılmaz. Bu pilot, daha önce incelenmiş sentetik test kayıtlarındadır; bağımsız yeni test, gerçek şirket veya hukuki doğrulama değildir. Atıf kontrolü kayıt kimliğinin varlığını sınar; açıklamanın doğruluğunu tek başına doğrulamaz.</p>
  </div>
}

export function PayablesSystem2Results() {
  const state = useApi<Reports>('/api/payables-system2/reports')
  const mismatch = state.data && (state.data.version !== 'payables_system2_v1' || state.data.reports.some(r => r.version !== 'payables_system2_v1' || !r.synthetic || r.new_blind_test || r.population_exact_llm))
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('System 2 deney kapsamı doğrulanamadı.') : state.error }
  return <Section title="System 2 · LLM ile ikinci değerlendirme" description="Makine öğrenmesi, kaynak kayıtlarla çalışan LLM ve birleşik sistemin aynı örneklemdeki karşılaştırması.">
    <p className="mb-3 text-sm text-muted-foreground">Bu bölüm araştırma sonuçlarını gösterir; ana ML modeli değiştirilmedi. <a className="underline underline-offset-4" href="/api/payables-system2/reports" download="system2-deney-sonuclari.json">Deney raporlarını indir</a></p>
    <Loadable state={checked} rows={4}>{data => data.reports.length ? <Completed reports={data.reports} /> : <p className="text-sm text-muted-foreground">LLM ölçümü henüz yayımlanmadı. Sonuçlar gerçek çalıştırma tamamlandıktan sonra gösterilecek.</p>}</Loadable>
  </Section>
}
