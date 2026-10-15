import { useState } from 'react'
import { Link } from 'react-router-dom'

import { ErrorBlock, LoadingBlock } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import type { ErpsimEvidence, ErpsimOutcome } from '@/lib/erpsim-api'
import { formatInteger, formatPercent } from '@/lib/format'
import { Evidence } from '@/pages/teacher-demo'

type Metric = {
  records: number; tp: number; fp: number; fn: number; tn: number
  precision: number | null; recall: number | null; f1: number | null
  positive_group_recall?: number | null; both_90_targets_met?: boolean
  average_precision?: number | null
}
type GroupReport = {
  analysis_id: string; candidates: string[]; completed_fits: number; limitations: string[]
  development: { rows: number; documents: number; positive_documents: number }
  grouping: { groups: number; positive_groups: number; groups_spanning_folds: number; mixed_label_groups: number }
  nested: { metrics: Metric; folds: { fold: number; selected_model: string; thresholds: Record<string, number>; outer_metrics: Metric }[] }
  candidate_nested_metrics: Record<string, Metric>
  deployment_selection: { selected_model: string; model_metrics: Record<string, Metric> }
}
type Example = { document_id: string; model: string; fold: number; score: number; threshold: number; flag: boolean; positive_scenarios: string[]; is_fraud: boolean }
type Examples = { total: number; items: Example[]; page: number; page_size: number }
const FILTERS: { key: ErpsimOutcome; label: string }[] = [
  { key: 'tp', label: 'TP · doğru alarm' }, { key: 'fp', label: 'FP · yanlış alarm' },
  { key: 'fn', label: 'FN · kaçırılan pozitif' }, { key: 'tn', label: 'TN · doğru negatif' },
]
const number = (value: number | null | undefined, digits = 4) => value == null ? '—' : value.toLocaleString('tr-TR', { maximumFractionDigits: digits })

function MetricTable({ metrics }: { metrics: Record<string, Metric> }) {
  return <div className="min-w-0 overflow-x-auto rounded-lg border"><table className="w-full min-w-[640px] text-left text-sm">
    <thead className="bg-muted/40"><tr>{['Sabit aday', 'TP / FP / FN', 'Precision', 'Recall', 'F1'].map((title) => <th className="p-3 font-medium" key={title}>{title}</th>)}</tr></thead>
    <tbody>{Object.entries(metrics).map(([name, metric]) => <tr key={name} className="border-t"><th className="p-3 text-xs font-medium">{name}</th><td className="p-3 tabular-nums">{metric.tp} / {metric.fp} / {metric.fn}</td><td className="p-3">{formatPercent(metric.precision)}</td><td className="p-3">{formatPercent(metric.recall)}</td><td className="p-3">{number(metric.f1)}</td></tr>)}</tbody>
  </table></div>
}

export function GroupedErpsimPage() {
  const [outcome, setOutcome] = useState<ErpsimOutcome>('fn')
  const [model, setModel] = useState('selected')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const reportState = useApi<GroupReport>('/api/erpsim-grouped/report')
  const params = new URLSearchParams({ outcome, model, page: String(page), page_size: '10' })
  const examplesState = useApi<Examples>(`/api/erpsim-grouped/examples?${params}`)
  const evidenceState = useApi<ErpsimEvidence>(selected ? `/api/erpsim-grouped/evidence/${encodeURIComponent(selected)}?model=${encodeURIComponent(model)}` : null)
  const reset = () => { setPage(1); setSelected(null) }
  if (reportState.error) return <main className="mx-auto max-w-5xl p-6"><ErrorBlock error={reportState.error} onRetry={reportState.reload} /></main>
  if (!reportState.data || reportState.loading) return <main className="mx-auto max-w-5xl p-6"><LoadingBlock rows={8} /></main>
  const report = reportState.data
  const metric = report.nested.metrics
  const currentMetric = model === 'selected' ? metric : report.candidate_nested_metrics[model]
  const finalMetric = report.deployment_selection.model_metrics[report.deployment_selection.selected_model]
  const evidence = !evidenceState.error && !evidenceState.loading && !examplesState.error && !examplesState.loading && evidenceState.data?.analysis_id === report.analysis_id ? evidenceState.data : undefined
  return <main className="mx-auto w-full min-w-0 max-w-6xl space-y-7 p-4 sm:p-8" data-testid="grouped-erpsim">
    <header className="border-b-4 border-emerald-800 pb-6">
      <p className="text-xs font-semibold uppercase tracking-widest text-emerald-800">SAP ERPsim V6 · yöntem doğrulaması</p>
      <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Benzer belgeleri ayırarak ölçün.</h1>
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted-foreground">Yayıncı etiketli oyun simülasyonu; önceden kullanılmış geliştirme verisinde üç dış ve iki iç grup katı. Gerçek şirket veya yeni kör test başarısı değildir. LLM kullanılmaz.</p>
      <Link to="/hoca-demo?version=v4" className="mt-3 inline-block text-sm underline underline-offset-4">Önceki toplantı demosu</Link>
    </header>

    <section aria-labelledby="nested-heading" className="min-w-0 space-y-4">
      <div><p className="text-xs font-semibold text-emerald-800">BİRİNCİL SONUÇ · DIŞ KAT KARARLARI</p><h2 id="nested-heading" className="mt-1 text-xl font-semibold">Model ve eşik bu belgelerle seçilmedi.</h2></div>
      <p className="max-w-3xl text-sm text-muted-foreground">Her dış katta seçim yalnız iç eğitim doğrulamasında yapılır. Her belge bir kez sayılır; katlar arasında model ve eşik değişebilir. Bütün negatif belgeler korunur.</p>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{[
        ['Precision', formatPercent(metric.precision), `${metric.tp} doğru / ${metric.tp + metric.fp} alarm`],
        ['Recall', formatPercent(metric.recall), `${metric.tp} bulunan / ${metric.tp + metric.fn} pozitif`],
        ['Pozitif grup yakalama', formatPercent(metric.positive_group_recall ?? null), 'Eş belge grupları bir kez sayılır'],
        ['Yanlış / kaçırılan', `${metric.fp} / ${metric.fn}`, 'FP / FN'],
      ].map(([label, value, note]) => <div key={label} className="min-w-0 rounded-lg border border-emerald-900/20 p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p><p className="mt-1 text-xs text-muted-foreground">{note}</p></div>)}</div>
      <p className={`rounded-md border p-3 text-sm ${metric.both_90_targets_met ? 'border-emerald-700 bg-emerald-50 text-emerald-950' : 'border-amber-700/30 bg-amber-50 text-amber-950'}`}>Precision ve recall birlikte %90, en az üç TP hedefi: <strong>{metric.both_90_targets_met ? 'Karşılandı' : 'Karşılanmadı'}</strong>. Bu küçük simülasyon örneklemi üretim uygunluğu sağlamaz.</p>
      <div className="grid gap-3 lg:grid-cols-3">{report.nested.folds.map((fold) => <article className="min-w-0 rounded-lg border p-4" key={fold.fold}><p className="text-xs text-muted-foreground">Dış kat {fold.fold + 1} · {formatInteger(fold.outer_metrics.records)} belge</p><h3 className="mt-2 break-all text-sm font-semibold">{fold.selected_model}</h3><p className="mt-1 text-xs">İç OOF eşiği {number(fold.thresholds[fold.selected_model], 6)}</p><p className="mt-3 text-sm">{fold.outer_metrics.tp} TP / {fold.outer_metrics.fp} FP / {fold.outer_metrics.fn} FN</p><p className="mt-1 text-xs text-muted-foreground">P {formatPercent(fold.outer_metrics.precision)} · R {formatPercent(fold.outer_metrics.recall)} · AP {number(fold.outer_metrics.average_precision)}</p></article>)}</div>
    </section>

    <section className="space-y-3 rounded-lg border p-4"><h2 className="text-lg font-semibold">Gruplar ve sabit aday karşılaştırması</h2><p className="text-sm text-muted-foreground">{formatInteger(report.development.rows)} kaynak satırı · {formatInteger(report.development.documents)} belge · {report.development.positive_documents} pozitif · {formatInteger(report.grouping.groups)} ham imza grubu. Katlar arasında bölünen grup: <strong>{report.grouping.groups_spanning_folds}</strong>. Karışık etiketli grup: {report.grouping.mixed_label_groups}.</p><p className="text-xs text-muted-foreground">Her adayın eşiği ilgili dış eğitimin iç OOF'sinde seçilmiştir. Bu tabloyu görüp en iyi adayı ana sonuç diye seçmiyoruz; üstteki sonuç önceden tanımlanmış seçim yöntemine aittir.</p><MetricTable metrics={report.candidate_nested_metrics} /></section>

    <section className="min-w-0 space-y-3" aria-labelledby="examples-heading">
      <h2 id="examples-heading" className="text-xl font-semibold">Dış kat kararını kaynak belgeye bağlayın.</h2>
      <label className="flex max-w-lg flex-col gap-1 text-sm">İncelenen karar<select aria-label="İncelenen karar" value={model} className="min-w-0 rounded-md border bg-background p-2" onChange={(event) => { setModel(event.target.value); reset() }}><option value="selected">İç katlarda seçilen yöntem · ana sonuç</option>{report.candidates.map((candidate) => <option value={candidate} key={candidate}>{candidate}</option>)}</select></label>
      <div className="flex flex-wrap gap-2">{FILTERS.map((filter) => <Button key={filter.key} size="sm" variant={outcome === filter.key ? 'default' : 'outline'} onClick={() => { setOutcome(filter.key); reset() }}>{filter.label} · {formatInteger(currentMetric[filter.key])}</Button>)}</div>
      {examplesState.error ? <ErrorBlock error={examplesState.error} onRetry={examplesState.reload} /> : examplesState.loading || !examplesState.data ? <LoadingBlock rows={4} /> : <>
        <div className="min-w-0 overflow-x-auto rounded-lg border"><table className="w-full min-w-[640px] text-left text-sm"><thead className="bg-muted/40"><tr>{['Belge', 'Dış kat modeli', 'Skor / eşik', 'İncele'].map((label) => <th className="p-3" key={label}>{label}</th>)}</tr></thead><tbody>{examplesState.data.items.map((item) => <tr className="border-t" key={item.document_id}><td className="p-3 text-xs">{item.document_id}<p className="mt-1 text-muted-foreground">{item.positive_scenarios.join(', ') || 'Negatif yayıncı etiketi'}</p></td><td className="p-3 text-xs">Kat {item.fold + 1}<p>{item.model}</p></td><td className="p-3 tabular-nums">{number(item.score)} / {number(item.threshold)}</td><td className="p-3"><Button size="sm" variant="outline" onClick={() => setSelected(item.document_id)}>Aç</Button></td></tr>)}</tbody></table></div>
        <div className="flex items-center justify-between gap-3 text-xs text-muted-foreground"><p>{formatInteger(examplesState.data.total)} belge · sayfa {page}</p><div className="flex gap-2"><Button size="sm" variant="outline" disabled={page === 1} onClick={() => { setPage(page - 1); setSelected(null) }}>Önceki</Button><Button size="sm" variant="outline" disabled={page * 10 >= examplesState.data.total} onClick={() => { setPage(page + 1); setSelected(null) }}>Sonraki</Button></div></div>
      </>}
      {selected && (evidenceState.error ? <ErrorBlock error={evidenceState.error} onRetry={evidenceState.reload} /> : evidenceState.loading ? <LoadingBlock rows={5} /> : evidence ? <Evidence key={`${selected}:${model}`} evidence={evidence} /> : null)}
    </section>

    <details className="min-w-0 rounded-lg border p-4"><summary className="cursor-pointer font-semibold">Son kullanım modeli · ayrı geliştirme seçimi</summary><p className="mt-3 break-all text-sm">{report.deployment_selection.selected_model}</p><p className="mt-2 text-sm text-muted-foreground">Tüm dış aday OOF skorlarından seçildi; bu seçim ölçümü iyimser olabilir ve üstteki nested sonuç değildir. Son model bütün geliştirmede yeniden eğitildi. {report.completed_fits} sınıflandırıcı tamamlandı.</p><p className="mt-2 text-sm">Seçim ölçümü: {finalMetric.tp} TP / {finalMetric.fp} FP / {finalMetric.fn} FN · P {formatPercent(finalMetric.precision)} · R {formatPercent(finalMetric.recall)} · AP {number(finalMetric.average_precision)}</p></details>
    <footer className="min-w-0 space-y-3 border-t pt-5 text-xs text-muted-foreground"><ul className="space-y-1">{report.limitations.map((note) => <li key={note}>{note}</li>)}</ul><p className="break-all">Analiz kimliği: {report.analysis_id}</p></footer>
  </main>
}
