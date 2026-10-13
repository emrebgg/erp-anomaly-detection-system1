import { useState } from 'react'
import { AlertTriangle, FileSearch, FlaskConical, Layers3, ShieldAlert } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Pagination, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import { erpsimEvidenceUrl, erpsimExamplesUrl, type ErpsimEvidence, type ErpsimExamplesPage, type ErpsimMetric, type ErpsimOutcome, type ErpsimReport } from '@/lib/erpsim-api'
import { formatInteger, formatPercent } from '@/lib/format'

const PAGE_SIZE = 20
const OUTCOMES: { value: ErpsimOutcome; label: string }[] = [
  { value: 'fn', label: 'Kaçırılan pozitif (FN)' },
  { value: 'fp', label: 'Yanlış alarm (FP)' },
  { value: 'tp', label: 'Doğru alarm (TP)' },
  { value: 'tn', label: 'Doğru negatif (TN)' },
]

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (Array.isArray(value)) return value.map(display).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function humanize(value: string): string {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toLocaleUpperCase('tr-TR'))
}

function percent(value: number | null): string {
  return formatPercent(value, 1)
}

function decimal(value: number, digits = 3): string {
  return value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

function intervalText(value: [number, number] | null): string {
  return value ? `${formatPercent(value[0], 1)} – ${formatPercent(value[1], 1)}` : '–'
}

function metricCell(metric: ErpsimMetric, key: 'precision' | 'recall' | 'f1' | 'average_precision'): string {
  return key === 'average_precision' ? (metric[key] === null ? '–' : decimal(metric[key] as number)) : percent(metric[key])
}

function MetricTable({ title, metrics, models, note, baselineMetric, thresholds }: { title: string; metrics: Record<string, ErpsimMetric>; models: string[]; note?: string; baselineMetric?: { name: string; metric: ErpsimMetric }; thresholds?: Record<string, number> }) {
  return (
    <div>
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      {note && <p className="mb-3 text-xs text-muted-foreground">{note}</p>}
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[60rem] text-left text-sm">
          <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Model</th><th className="px-3 py-2">P</th><th className="px-3 py-2">R</th><th className="px-3 py-2">F1</th><th className="px-3 py-2">AP</th><th className="px-3 py-2">TP</th><th className="px-3 py-2">FP</th><th className="px-3 py-2">FN</th><th className="px-3 py-2">TN</th><th className="px-3 py-2">Alarm</th><th className="px-3 py-2">Kayıt</th><th className="px-3 py-2">Eşik</th></tr></thead>
          <tbody className="divide-y">
            {baselineMetric && <MetricRow model={`Baseline · ${baselineMetric.name}`} metric={baselineMetric.metric} />}
            {models.map((model) => {
              const metric = metrics[model]
              if (!metric) return <tr key={model}><th className="px-3 py-2 font-medium">{model}</th><td className="px-3 py-2" colSpan={11}>Metrik yok</td></tr>
              return <MetricRow key={model} model={model} metric={metric} threshold={thresholds?.[model]} />
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function MetricRow({ model, metric, threshold }: { model: string; metric: ErpsimMetric; threshold?: number }) {
  return <tr><th scope="row" className="px-3 py-2 font-medium">{model}</th><td className="px-3 py-2 tabular-nums">{metricCell(metric, 'precision')}</td><td className="px-3 py-2 tabular-nums">{metricCell(metric, 'recall')}</td><td className="px-3 py-2 tabular-nums">{metricCell(metric, 'f1')}</td><td className="px-3 py-2 tabular-nums">{metricCell(metric, 'average_precision')}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.tp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.fp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.fn)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.tn)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.alarms)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.records)}</td><td className="px-3 py-2 tabular-nums">{threshold === undefined ? '–' : decimal(threshold, 5)}</td></tr>
}

function SelectedTestIntervals({ metric }: { metric: ErpsimMetric }) {
  return (
    <div className="mt-4 rounded-lg border bg-muted/20 p-4">
      <h3 className="text-sm font-semibold">Seçilen model · belge düzeyi %95 Wilson aralıkları</h3>
      <p className="mt-1 text-xs leading-relaxed text-muted-foreground">Yalnız yeniden kullanılmış fraud 3 koşusundaki tanımlı belge etiketleri için betimleyici aralık. Belge bağımsızlığı varsayar ve aynı simülasyon koşusundaki ortak etkileri hesaba katmaz.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <StatTile label="Precision aralığı" value={intervalText(metric.precision_interval95)} hint={`${formatInteger(metric.tp)} TP / ${formatInteger(metric.tp + metric.fp)} alarm`} />
        <StatTile label="Recall aralığı" value={intervalText(metric.recall_interval95)} hint={`${formatInteger(metric.tp)} TP / ${formatInteger(metric.tp + metric.fn)} pozitif belge`} />
      </div>
    </div>
  )
}

function NormalStressTable({ report }: { report: ErpsimReport }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full min-w-[35rem] text-left text-sm">
        <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Model</th><th className="px-3 py-2">Yanlış pozitif (FP)</th><th className="px-3 py-2">Doğru negatif (TN)</th><th className="px-3 py-2">Belge</th><th className="px-3 py-2">Alarm oranı</th><th className="px-3 py-2">Eşik</th></tr></thead>
        <tbody className="divide-y">{report.candidates.map((model) => {
          const metric = report.normal_stress.model_metrics[model]
          const rate = metric.records ? metric.fp / metric.records : null
          return <tr key={model}><th scope="row" className="px-3 py-2 font-medium">{model}</th><td className="px-3 py-2 tabular-nums">{formatInteger(metric.fp)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.tn)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(metric.records)}</td><td className="px-3 py-2 tabular-nums">{formatPercent(rate, 2)}</td><td className="px-3 py-2 tabular-nums">{report.thresholds[model] === undefined ? '–' : decimal(report.thresholds[model], 5)}</td></tr>
        })}</tbody>
      </table>
    </div>
  )
}

function DataGrid({ values }: { values: Record<string, unknown> }) {
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {Object.entries(values).map(([key, value]) => (
        <div key={key} className="min-w-0 border-b py-2 text-sm">
          <dt className="text-xs text-muted-foreground">{humanize(key)}</dt>
          <dd className="break-words font-medium">{display(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function FoldTable({ report }: { report: ErpsimReport }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full min-w-[42rem] text-left text-sm">
        <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Kat</th><th className="px-3 py-2">Eğitim belge</th><th className="px-3 py-2">Eğitim pozitif belge</th><th className="px-3 py-2">Doğrulama belge</th><th className="px-3 py-2">Doğrulama pozitif belge</th></tr></thead>
        <tbody className="divide-y">{report.development.folds.map((fold) => <tr key={String(fold.fold)}><th scope="row" className="px-3 py-2 font-medium">{fold.fold}</th><td className="px-3 py-2 tabular-nums">{formatInteger(fold.train_documents)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(fold.train_positive_documents)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(fold.validation_documents)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(fold.validation_positive_documents)}</td></tr>)}</tbody>
      </table>
    </div>
  )
}

function EvidencePanel({ documentId, model }: { documentId: string | null; model: string }) {
  const state = useApi<ErpsimEvidence>(documentId ? erpsimEvidenceUrl(documentId, model) : null)
  if (!documentId) return <p className="text-sm text-muted-foreground">Belge kanıtını görmek için sonuç listesinden belge seçin.</p>
  return (
    <Loadable state={state} rows={5}>
      {(evidence) => <EvidenceView evidence={evidence} />}
    </Loadable>
  )
}

function EvidenceView({ evidence }: { evidence: ErpsimEvidence }) {
  return (
    <div className="flex flex-col gap-4">
      <Alert>
        <AlertTitle>Yayıncı simülasyon etiketi · {evidence.is_fraud ? 'pozitif' : 'negatif'}</AlertTitle>
        <AlertDescription>İncelenen model: {evidence.selected_model} · karar: {evidence.flag ? 'alarm' : 'alarm yok'} · skor {decimal(evidence.score, 5)} · eşik {decimal(evidence.threshold, 5)}. Deneyde OOF ile seçilen model: {evidence.experiment_selected_model}. Bu etiket gerçek şirket hilesi veya hukuki ihlal doğrulaması değildir.</AlertDescription>
      </Alert>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Belge özeti</h3>
        <DataGrid values={{ document_id: evidence.document_id, source_rows_total: evidence.source_rows_total, scenarios: evidence.positive_scenarios.join(', ') || 'Yok' }} />
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Model skorları · olasılık olarak yorumlanmamalı</h3>
        <DataGrid values={Object.fromEntries(Object.entries(evidence.model_scores).map(([model, item]) => [model, `skor ${decimal(item.score, 5)} · eşik ${decimal(item.threshold, 5)} · ${item.flag ? 'alarm' : 'alarm yok'}`]))} />
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Kullanılan model girdileri · nedensel açıklama değildir</h3>
        <DataGrid values={evidence.feature_values} />
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Ham kaynak satırları · {formatInteger(evidence.source_rows.length)} / {formatInteger(evidence.source_rows_total)}</h3>
        {evidence.source_rows_total > evidence.source_rows.length && <p className="mb-2 text-xs text-muted-foreground">Belge kanıtı en fazla 100 kaynak satırı içerir.</p>}
        <div className="flex flex-col gap-2">
          {evidence.source_rows.map((row, index) => <details key={index} className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kaynak satır {index + 1}</summary><div className="mt-2"><DataGrid values={row} /></div></details>)}
        </div>
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Kapsam ve sınırlamalar</h3>
        <p className="mb-2 text-sm text-muted-foreground">{evidence.scope_note}</p>
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{evidence.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
      </div>
      <p className="text-xs text-muted-foreground">Analiz {evidence.analysis_id}</p>
    </div>
  )
}

export function LabeledErpsimPage() {
  const [outcome, setOutcome] = useState<ErpsimOutcome>('fn')
  const [model, setModel] = useState('selected')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const reportState = useApi<ErpsimReport>('/api/erpsim-context/report')
  const examplesState = useApi<ErpsimExamplesPage>(erpsimExamplesUrl(outcome, page, PAGE_SIZE, model))

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Etiketli ERPsim deneyi" description="SAP ERPsim muhasebe kayıtlarında ekonomik ve belge bağlamı özelliklerinin geliştirme ve yeniden kullanılmış koşu sonuçları." />
      <Alert className="border-amber-500/60 bg-amber-500/10">
        <AlertTriangle aria-hidden />
        <AlertTitle>Geliştirme OOF ve yeniden kullanılmış koşu stresi · kör test yok</AlertTitle>
        <AlertDescription>ERPsim kayıtları simülasyondur. Fraud 3 önceki deneyde görüldü ve burada yalnız yeniden kullanılmış stres karşılaştırmasıdır; normal 1 de bağımsız kör test değildir. Sonuçlar gerçek şirketlerde hile tespit başarısı veya hukuki kanıt göstermez.</AlertDescription>
      </Alert>
      <Loadable state={reportState} rows={6}>
        {(report) => (
          <>
            <Section title="Deney protokolü" description={report.scope_note}>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <StatTile label="Geliştirme satırı" value={formatInteger(report.development.rows)} hint={`${formatInteger(report.development.documents)} belge`} />
                <StatTile label="Pozitif geliştirme belgesi" value={formatInteger(report.development.positive_documents)} hint={`${formatInteger(report.development.positive_rows)} simülasyon satırı`} />
                <StatTile label="Yeniden kullanılan fraud 3" value={formatInteger(report.test.positive_documents)} hint={`${formatInteger(report.test.positive_rows)} pozitif satır · kör test değil`} />
                <StatTile label="Normal 1 stres" value={formatInteger(report.normal_stress.documents)} hint={`${formatInteger(report.normal_stress.rows)} negatif satır · recall ölçülmez`} />
              </div>
              <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(18rem,1fr)]">
                <div className="rounded-lg border p-4">
                  <div className="mb-3 flex items-center gap-2"><Layers3 className="size-4 text-muted-foreground" aria-hidden /><h3 className="text-sm font-semibold">Katlara göre belge ayrımı</h3></div>
                  <FoldTable report={report} />
                </div>
                <div className="rounded-lg border p-4">
                  <div className="mb-3 flex items-center gap-2"><ShieldAlert className="size-4 text-muted-foreground" aria-hidden /><h3 className="text-sm font-semibold">Yorumlama sınırı</h3></div>
                  <p className="text-sm leading-relaxed text-muted-foreground">Model seçimi ve eşik OOF geliştirme skorlarına dayanır. Katlar aynı simülasyon koşularındaki belgeleri ayırır; bağımsız şirket, dönem veya yeni fraud türü performansı ölçmez.</p>
                  <p className="mt-3 text-xs text-muted-foreground">Seçilen model: <strong>{report.selected_model}</strong> · değerlendirme: {report.evaluation_kind} · durum: {report.protocol.evaluation_status}</p>
                  <p className="mt-1 break-all text-xs text-muted-foreground">Analiz kimliği: {report.analysis_id}</p>
                </div>
              </div>
              {report.limitations.length > 0 && <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-muted-foreground">{report.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
            </Section>

            <Section title="Geliştirme OOF sonuçları" description="Tüm sabit adayların belge gruplu, out-of-fold geliştirme metrikleri. Bu tablo bağımsız test değildir.">
              <MetricTable title="OOF · aday modeller" metrics={report.oof_metrics} models={report.candidates} thresholds={report.thresholds} note="P: precision · R: recall · AP: average precision. Kayıt sayısı metrikin paydasını gösterir; aynı belgedeki satırlar ilişkili olabilir." />
            </Section>

            <Section title="Fraud 3 · yeniden kullanılmış koşu karşılaştırması" description="Önceki çalışmada görülmüş test koşusu. Yalnız geriye dönük stres karşılaştırması olarak gösterilir.">
              <MetricTable title="Baseline ve aday modeller" metrics={report.test.model_metrics} models={report.candidates} thresholds={report.thresholds} baselineMetric={{ name: report.baseline.selected_model, metric: report.baseline.document_metrics }} note="Kayıt sütunu metrik paydasını gösterir. Baseline ve aday model paydaları farklıysa P/R/F1 doğrudan karşılaştırılamaz. Skorlar kalibre edilmiş hile olasılıkları değildir." />
              <SelectedTestIntervals metric={report.test.model_metrics[report.selected_model]} />
              <div className="mt-5">
                <h3 className="mb-2 text-sm font-semibold">Senaryo bazında belge recall</h3>
                <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[30rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Yayıncı senaryosu</th><th className="px-3 py-2">Pozitif belge</th><th className="px-3 py-2">Tespit edilen belge</th><th className="px-3 py-2">Recall</th></tr></thead><tbody className="divide-y">{report.test.scenario_recall.map((item) => <tr key={item.scenario}><th scope="row" className="px-3 py-2 font-medium">{item.scenario}</th><td className="px-3 py-2 tabular-nums">{formatInteger(item.positive_documents)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.detected_documents)}</td><td className="px-3 py-2 tabular-nums">{percent(item.recall)}</td></tr>)}</tbody></table></div>
              </div>
            </Section>

            <Section title="Normal 1 · negatif stres" description="Bu koşuda pozitif etiket bulunmadığından precision, recall ve F1 anlamlı değildir. İnceleme alarm sayısına odaklanın.">
              <NormalStressTable report={report} />
            </Section>

            <Section title="Belge örnekleri ve kaynak kanıtı" description="TP, FP, FN veya TN belgelerini seçip model skorlarını, özellik değerlerini ve ham kaynak satırlarını inceleyin.">
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <Select value={model} onValueChange={(value) => { setModel(value); setPage(1); setSelected(null) }}>
                  <SelectTrigger className="w-80" aria-label="İncelenen model"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="selected">Deneyde seçilen: {report.selected_model}</SelectItem>
                    {report.candidates.map((candidate) => <SelectItem key={candidate} value={candidate}>{candidate}</SelectItem>)}
                  </SelectContent>
                </Select>
                <Select value={outcome} onValueChange={(value) => { setOutcome(value as ErpsimOutcome); setPage(1); setSelected(null) }}>
                  <SelectTrigger className="w-72" aria-label="Belge sonucu"><SelectValue /></SelectTrigger>
                  <SelectContent>{OUTCOMES.map((item) => <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>)}</SelectContent>
                </Select>
                <span className="text-xs text-muted-foreground">Bu seçim inceleme filtresidir; doğrulamada seçilen deney modelini değiştirmez.</span>
                <span className="text-xs text-muted-foreground">Yayıncı etiketi, gerçek şirket doğrulaması değildir.</span>
              </div>
              <Loadable state={examplesState} rows={4}>
                {(result) => (
                  <>
                    <p className="mb-3 text-xs text-muted-foreground">İncelenen model: <strong>{result.model}</strong> · deneyin OOF seçimi ve eşikleri değişmez.</p>
                    <div className="overflow-x-auto rounded-lg border">
                      <table className="w-full min-w-[44rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Belge</th><th className="px-3 py-2">Yayıncı senaryosu</th><th className="px-3 py-2">Kaynak satır</th><th className="px-3 py-2">Pozitif satır</th><th className="px-3 py-2">Model sonucu</th><th className="px-3 py-2">Skor</th></tr></thead><tbody className="divide-y">{result.items.map((item) => <tr key={item.document_id} className={`hover:bg-muted/40 ${selected === item.document_id ? 'bg-muted/50' : ''}`}><th scope="row" className="px-3 py-2 font-medium"><button type="button" aria-pressed={selected === item.document_id} onClick={() => setSelected(item.document_id)} className="rounded-sm text-left underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">{item.document_id}</button></th><td className="px-3 py-2">{item.positive_scenarios.join(', ') || '–'}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.source_rows)}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.positive_source_rows)}</td><td className="px-3 py-2">{item.flag ? 'Alarm' : 'Alarm yok'}</td><td className="px-3 py-2 tabular-nums">{decimal(item.score, 5)}</td></tr>)}</tbody></table>
                      {result.items.length === 0 && <p className="p-4 text-sm text-muted-foreground">Bu sonuç türünde belge yok.</p>}
                    </div>
                    <Pagination page={result.page} pageSize={PAGE_SIZE} total={result.total} onPage={(next) => { setPage(next); setSelected(null) }} />
                  </>
                )}
              </Loadable>
              <div className="mt-5 border-t pt-5">
                <div className="mb-3 flex items-center gap-2"><FileSearch className="size-4 text-muted-foreground" aria-hidden /><h3 className="text-sm font-semibold">Kaynak kanıtı</h3></div>
                <EvidencePanel documentId={selected} model={model} />
              </div>
            </Section>
            <p className="flex items-center gap-2 text-xs text-muted-foreground"><FlaskConical className="size-3.5" aria-hidden />Simülasyon etiketleri yöntem geliştirme ve stres değerlendirmesi içindir; gerçek şirket hilesi veya hukuki ihlal kanıtı değildir.</p>
          </>
        )}
      </Loadable>
    </div>
  )
}
