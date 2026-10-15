import { useState } from 'react'
import { ArrowUpRight, Check, CircleAlert, FileSearch, FlaskConical, RotateCcw } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { ErrorBlock, LoadingBlock } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { erpsimEvidenceUrl, erpsimExamplesUrl, type ErpsimEvidence, type ErpsimExamplesPage, type ErpsimMetric, type ErpsimModelAttribution, type ErpsimOutcome, type ErpsimReport, type ErpsimVersion } from '@/lib/erpsim-api'
import { formatInteger, formatPercent } from '@/lib/format'

const OUTCOMES: { key: ErpsimOutcome; label: string; short: string; tone: string }[] = [
  { key: 'tp', label: 'Doğru alarm', short: 'TP', tone: 'border-emerald-700 bg-emerald-950 text-emerald-50' },
  { key: 'fp', label: 'Yanlış alarm', short: 'FP', tone: 'border-amber-600 bg-amber-400 text-amber-950' },
  { key: 'fn', label: 'Kaçırılan pozitif', short: 'FN', tone: 'border-rose-700 bg-rose-950 text-rose-50' },
  { key: 'tn', label: 'Doğru negatif', short: 'TN', tone: 'border-slate-500 bg-slate-700 text-white' },
]

const FIELD_LABELS: Record<string, string> = {
  record_id: 'Kaynak satır', document_id: 'Muhasebe belgesi', 'amount in local currency': 'Yerel para tutarı',
  quantity: 'Miktar', 'G/L account': 'G/L hesabı', 'account type': 'Hesap türü', transaction: 'İşlem',
  'total stock': 'Toplam stok', 'total value': 'Stok değeri', 'base unit of measure': 'Ölçü birimi',
  Label: 'Yayıncı etiketi', inspection_score: 'Model satır skoru',
}

function labelFor(key: string) {
  return FIELD_LABELS[key] ?? key.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toLocaleUpperCase('tr-TR'))
}

function show(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function pct(value: number | null) { return formatPercent(value, 1) }
function decimal(value: number, digits = 4) { return value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) }
function decimalOrDash(value: number | null | undefined, digits = 5) { return value == null ? '–' : decimal(value, digits) }

function OutcomeBadge({ outcome }: { outcome: ErpsimOutcome }) {
  const item = OUTCOMES.find((candidate) => candidate.key === outcome)!
  return <span className={`inline-flex min-w-9 items-center justify-center rounded px-2 py-1 text-xs font-bold tracking-wide ${item.tone}`}>{item.short}</span>
}

function MetricCard({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <div className="border-l-2 border-emerald-700 pl-3 py-1"><p className="text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">{label}</p><p className="mt-1 text-2xl font-semibold tabular-nums tracking-tight">{value}</p><p className="mt-1 text-xs text-muted-foreground">{detail}</p></div>
}

function metricDetail(metric: ErpsimMetric, key: 'precision' | 'recall') {
  return key === 'precision'
    ? `${formatInteger(metric.tp)} doğru / ${formatInteger(metric.tp + metric.fp)} alarm`
    : `${formatInteger(metric.tp)} bulunan / ${formatInteger(metric.tp + metric.fn)} pozitif belge`
}

function ScopeStep({ version, report }: { version: ErpsimVersion; report: ErpsimReport }) {
  return <section className="border-t-2 border-emerald-800 pt-5" aria-labelledby="scope-title">
    <div className="grid min-w-0 grid-cols-1 gap-5 md:grid-cols-[10rem_minmax(0,1fr)]">
      <div><p className="font-mono text-xs tracking-[0.14em] text-emerald-800">ADIM 01 · KAPSAM</p><h2 id="scope-title" className="mt-2 text-lg font-semibold">Hangi veriye bakıyoruz?</h2></div>
      <div className="grid min-w-0 grid-cols-1 gap-5 sm:grid-cols-3">
        <div><p className="text-xs text-muted-foreground">Kaynak</p><p className="mt-1 font-medium">SAP ERPsim muhasebe kayıtları</p><p className="mt-1 text-xs leading-relaxed text-muted-foreground">Tamamlanmış muhasebe belgeleri; {formatInteger(report.test.documents)} stres belgesi.</p></div>
        <div><p className="text-xs text-muted-foreground">Etiket</p><p className="mt-1 font-medium">Yayıncı simülasyon senaryoları</p><p className="mt-1 text-xs leading-relaxed text-muted-foreground">Simülatörün pozitif / negatif belge etiketi. Gerçek şirket doğrulaması değildir.</p></div>
        <div><p className="text-xs text-muted-foreground">Çalışma</p><p className="mt-1 font-medium">ERPsim {version.toUpperCase()}</p><p className="mt-1 text-xs leading-relaxed text-muted-foreground">{report.scope_note}</p></div>
      </div>
    </div>
  </section>
}

function OutcomeSummary({ outcome, metric }: { outcome: ErpsimOutcome; metric: ErpsimMetric }) {
  const count = metric[outcome]
  const item = OUTCOMES.find((candidate) => candidate.key === outcome)!
  return <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-y bg-muted/20 px-4 py-3">
    <OutcomeBadge outcome={outcome} />
    <strong className="text-lg tabular-nums">{formatInteger(count)} belge</strong>
    <span className="text-sm text-muted-foreground">{item.label} · seçilen modelin stres koşusu sonucu</span>
  </div>
}

function signedDecimal(value: number) {
  return value > 0 ? `+${decimal(value, 5)}` : value < 0 ? `−${decimal(Math.abs(value), 5)}` : decimal(0, 5)
}

function TreeShapPanel({ attribution }: { attribution?: ErpsimModelAttribution }) {
  if (!attribution) return null
  const maxMagnitude = Math.max(...attribution.contributions.map((item) => Math.abs(item.contribution)), 0)
  const shownContribution = attribution.contributions.reduce((sum, item) => sum + item.contribution, 0)
  const reconstructedMargin = attribution.base_value + shownContribution + attribution.other_contribution

  return <details className="mt-4 min-w-0 max-w-full rounded-lg border border-emerald-900/20 p-3">
    <summary className="cursor-pointer break-words text-sm font-semibold">Model katkıları (TreeSHAP)</summary>
    <div className="mt-3 min-w-0 max-w-full space-y-4">
      <p className="text-xs leading-relaxed text-muted-foreground">Ağaç modelinin ham log-odds skoruna katkılarını gösterir. Katkılar nedensel açıklama, hukuki kanıt veya kalibre edilmiş hile olasılığı değildir. En fazla 12 özellik gösterilir; kalan katkılar “Diğer katkılar” içinde toplanır.</p>
      <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="min-w-0 rounded-md bg-muted/30 p-3"><p className="text-xs text-muted-foreground">Başlangıç değeri · ham log-odds</p><p className="mt-1 break-all font-mono text-sm tabular-nums">{decimal(attribution.base_value, 5)}</p></div>
        <div className="min-w-0 rounded-md bg-muted/30 p-3"><p className="text-xs text-muted-foreground">Ham marj · ham log-odds</p><p className="mt-1 break-all font-mono text-sm tabular-nums">{decimal(attribution.raw_margin, 5)}</p></div>
        <div className="min-w-0 rounded-md bg-muted/30 p-3"><p className="text-xs text-muted-foreground">Model skoru · olasılık olarak kalibre edilmemiştir</p><p className="mt-1 break-all font-mono text-sm tabular-nums">{decimal(attribution.score, 5)}</p></div>
      </div>
      <div className="min-w-0 rounded-md border p-3">
        <div className="mb-2 flex min-w-0 flex-wrap items-baseline justify-between gap-2">
          <p className="text-xs font-medium">Katkı yönü · ham log-odds</p>
          <p className="text-xs text-muted-foreground">Pozitif skoru artırır · Negatif skoru azaltır</p>
        </div>
        {attribution.contributions.length > 0 ? <ol className="grid min-w-0 grid-cols-1 gap-2">
          {attribution.contributions.map((item) => {
            const magnitude = maxMagnitude === 0 ? 0 : Math.abs(item.contribution) / maxMagnitude * 100
            const positive = item.contribution > 0
            const negative = item.contribution < 0
            return <li key={item.feature} className="grid min-w-0 max-w-full grid-cols-1 items-center gap-x-3 gap-y-2 rounded-md border px-3 py-2 sm:grid-cols-[minmax(0,1fr)_minmax(7rem,0.8fr)_auto]">
              <div className="min-w-0">
                <p className="break-words text-sm font-medium">{labelFor(item.feature)}</p>
                <p className="break-words text-xs text-muted-foreground">Değer: {show(item.value)}</p>
              </div>
              <div className="grid h-4 min-w-0 grid-cols-[minmax(0,1fr)_2px_minmax(0,1fr)] items-center" aria-hidden="true">
                <div className="flex h-3 min-w-0 justify-end"><span className={`h-full rounded-l ${negative ? 'bg-slate-500' : ''}`} style={{ width: negative ? `${magnitude}%` : 0 }} /></div>
                <span className="h-4 w-0.5 bg-slate-400" />
                <div className="flex h-3 min-w-0 justify-start"><span className={`h-full rounded-r ${positive ? 'bg-emerald-700' : ''}`} style={{ width: positive ? `${magnitude}%` : 0 }} /></div>
              </div>
              <div className="min-w-0 text-left sm:text-right">
                <p className="break-all font-mono text-sm tabular-nums">{signedDecimal(item.contribution)}</p>
                <p className="text-xs text-muted-foreground">{positive ? 'Pozitif · artırır' : negative ? 'Negatif · azaltır' : 'Sıfır etki'}</p>
              </div>
            </li>
          })}
        </ol> : <p className="text-sm text-muted-foreground">Öne çıkan özellik katkısı bulunmuyor.</p>}
      </div>
      <div className="min-w-0 rounded-md bg-muted/30 p-3 text-xs leading-relaxed">
        <p className="font-medium">Toplanan katkılar</p>
        <p className="mt-1 break-words font-mono tabular-nums">Başlangıç {decimal(attribution.base_value, 5)} + gösterilen {decimal(shownContribution, 5)} + diğer katkılar {decimal(attribution.other_contribution, 5)} = ham marj {decimal(reconstructedMargin, 5)} · model ham marjı {decimal(attribution.raw_margin, 5)}</p>
        <p className="mt-1 text-muted-foreground">Eklemelilik farkı: {decimal(attribution.additivity_error, 5)} · katkı birimi: {attribution.unit}</p>
      </div>
      {attribution.notes.length > 0 && <ul className="grid min-w-0 gap-1 text-xs leading-relaxed text-muted-foreground">{attribution.notes.map((note, index) => <li key={`${index}-${note}`} className="break-words">{note}</li>)}</ul>}
    </div>
  </details>
}

export function Evidence({ evidence }: { evidence: ErpsimEvidence }) {
  const [showAll, setShowAll] = useState(false)
  const rows = showAll ? evidence.source_rows : evidence.source_rows.slice(0, 10)
  const isEnsemble = evidence.model_input_unit === 'ensemble'
  const fusionRule = evidence.pooling_rule === 'mean'
    ? 'Birleşik skor, bileşen skorlarının aritmetik ortalamasıdır; tabloda katkı veren her bileşen gösterilir.'
    : evidence.pooling_rule === 'max'
      ? 'Birleşik skor, bileşen skorlarının en yükseğidir; en yüksek skora eşit bileşenler katkı verir.'
      : ''
  return <div className="flex min-w-0 flex-col gap-5 border-t-2 border-slate-900 pt-5" aria-live="polite">
    <div className="flex min-w-0 flex-wrap items-start justify-between gap-3">
      <div><p className="font-mono text-xs tracking-[0.14em] text-emerald-800">BELGE KANITI</p><h3 className="mt-1 break-all text-xl font-semibold tracking-tight">{evidence.document_id}</h3><p className="mt-1 text-sm text-muted-foreground">{formatInteger(evidence.source_rows_total)} kaynak satırı · {evidence.positive_scenarios.join(', ') || 'pozitif senaryo yok'}</p></div>
      <OutcomeBadge outcome={evidence.is_fraud ? (evidence.flag ? 'tp' : 'fn') : (evidence.flag ? 'fp' : 'tn')} />
    </div>

    <div className="grid min-w-0 grid-cols-1 gap-4 border-y py-4 sm:grid-cols-2">
      <div><p className="text-xs uppercase tracking-wider text-muted-foreground">Model kararı</p><p className="mt-1 text-lg font-semibold">{evidence.flag ? 'Alarm' : 'Alarm yok'}</p><p className="mt-1 text-sm tabular-nums text-muted-foreground">Skor {decimal(evidence.score)} <span aria-hidden>·</span> eşik {decimal(evidence.threshold)}</p></div>
      <div><p className="text-xs uppercase tracking-wider text-muted-foreground">Yayıncı simülasyon etiketi</p><p className="mt-1 text-lg font-semibold">{evidence.is_fraud ? 'Pozitif' : 'Negatif'}</p><p className="mt-1 text-sm text-muted-foreground">Model tahmininden ayrı bir referans etikettir.</p></div>
    </div>

    <TreeShapPanel attribution={evidence.model_attribution} />

    <details className="group min-w-0 rounded-lg border p-3">
      <summary className="cursor-pointer text-sm font-semibold">Model ayrıntıları <span className="font-normal text-muted-foreground">· girdi ve skor kaynağı</span></summary>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-md bg-muted/30 p-3"><p className="text-xs text-muted-foreground">Model girdisi</p><p className="mt-1 text-sm">{isEnsemble ? 'Birden fazla bileşen modeli' : evidence.model_input_unit === 'source_row' ? `Odak satır ${show(evidence.focus_record_id)}` : 'Belge düzeyi'}</p><p className="mt-1 text-xs text-muted-foreground">Girdi değerleri skorla ilişkilidir; nedensel açıklama değildir.</p></div>
        <div className="rounded-md bg-muted/30 p-3"><p className="text-xs text-muted-foreground">{isEnsemble ? 'Birleşim kuralı' : 'Belge skoru havuzlama'}</p><p className="mt-1 text-sm">{isEnsemble ? (evidence.pooling_rule === 'mean' ? 'Bileşen skorlarının ortalaması' : evidence.pooling_rule === 'max' ? 'Bileşen skorlarının maksimumu' : '–') : evidence.pooling_rule === 'top_two_mean' ? 'En yüksek iki satır skorunun ortalaması' : evidence.pooling_rule === 'max' ? 'En yüksek satır skoru' : 'Belge modeli'}</p><p className="mt-1 text-xs text-muted-foreground">Katkı veren kaynak satırları: {evidence.contributing_record_ids?.map(show).join(', ') || 'bildirilmedi'}</p></div>
      </div>
      {isEnsemble && evidence.component_evidence && <section className="mt-4 min-w-0 border-t pt-4" aria-labelledby="fusion-components-title">
        <h4 id="fusion-components-title" className="text-sm font-semibold">Birleşimi oluşturan model skorları</h4>
        <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{fusionRule} Bileşenlerin kendi eşik ve alarm sonuçları aşağıda ayrı gösterilir; üstteki karar birleşik modelin kararıdır.</p>
        <div className="mt-3 w-full min-w-0 max-w-full overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[48rem] text-left text-sm"><thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Bileşen</th><th className="px-3 py-2">Bileşen skoru</th><th className="px-3 py-2">Birleşimdeki rolü</th><th className="px-3 py-2">Bileşenin kendi eşiği</th><th className="px-3 py-2">Bileşenin kendi kararı</th><th className="px-3 py-2">Ayrıntı</th></tr></thead>
            <tbody className="divide-y">{evidence.component_evidence.map((component) => <tr key={component.key}><th scope="row" className="px-3 py-2 font-medium">{component.key}</th><td className="px-3 py-2 tabular-nums">{decimal(component.score)}</td><td className="px-3 py-2">{component.active_in_fusion ? (evidence.pooling_rule === 'mean' ? 'Katkı veriyor' : 'Maksimum bileşen') : 'Katkı vermiyor'}</td><td className="px-3 py-2 tabular-nums">{decimal(component.parent_threshold)}</td><td className="px-3 py-2">{component.parent_flag ? 'Alarm' : 'Alarm yok'} <span className="text-xs text-muted-foreground">(bileşen eşiğiyle)</span></td><td className="px-3 py-2"><details><summary className="cursor-pointer text-xs font-medium">Girdi ve satırlar</summary><p className="mt-2 text-xs text-muted-foreground">Model: {component.model} · ERPsim {component.version.toUpperCase()} · odak: {show(component.focus_record_id)}</p><p className="mt-1 break-words text-xs"><span className="text-muted-foreground">Katkı veren kaynak satırları: </span>{component.contributing_record_ids.map(show).join(', ') || 'yok'}</p><p className="mt-1 text-xs text-muted-foreground">Bileşen girdileri ve skor ilişkisini gösterir; nedensel açıklama değildir.</p><dl className="mt-2 grid gap-x-4 sm:grid-cols-2">{Object.entries(component.feature_values).map(([key, value]) => <div key={key} className="border-b py-1.5 text-xs"><dt className="text-muted-foreground">{labelFor(key)}</dt><dd className="break-words font-medium">{show(value)}</dd></div>)}</dl></details></td></tr>)}</tbody>
          </table>
        </div>
      </section>}
      {!isEnsemble && <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {Object.entries(evidence.model_scores).map(([name, score]) => <div key={name} className="flex min-w-0 items-center justify-between gap-3 border-t py-2 text-sm"><span className="min-w-0 break-all">{name}</span><span className="shrink-0 tabular-nums">{decimal(score.score)} / {decimal(score.threshold)} · {score.flag ? 'alarm' : 'alarm yok'}</span></div>)}
      </div>}
      <details className="mt-3 min-w-0 rounded-md border p-3"><summary className="cursor-pointer text-sm font-medium">Model özellik değerleri · {formatInteger(Object.keys(evidence.feature_values).length)} alan</summary><dl className="mt-3 grid min-w-0 grid-cols-1 gap-x-4 sm:grid-cols-2">{Object.entries(evidence.feature_values).map(([key, value]) => <div key={key} className="min-w-0 border-b py-2 text-sm"><dt className="text-xs text-muted-foreground">{labelFor(key)}</dt><dd className="break-words font-medium">{show(value)}</dd></div>)}</dl></details>
    </details>

    <div className="min-w-0">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-2"><div><h4 className="font-semibold">Kaynak satırlar</h4><p className="text-xs text-muted-foreground">ERPsim kaynağındaki gerçek sütun değerleri</p></div><span className="text-xs tabular-nums text-muted-foreground">{formatInteger(rows.length)} / {formatInteger(evidence.source_rows_total)}</span></div>
      <div className="w-full min-w-0 max-w-full overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[58rem] text-left text-sm"><thead className="bg-slate-900 text-white"><tr>{['record_id', 'amount in local currency', 'quantity', 'G/L account', 'account type', 'transaction', 'total stock', 'Label'].map((field) => <th key={field} className="whitespace-nowrap px-3 py-2 text-xs font-medium">{labelFor(field)}</th>)}</tr></thead>
          <tbody className="divide-y">{rows.map((row, index) => <tr key={String(row.record_id ?? index)} className={row.record_id === evidence.focus_record_id ? 'bg-emerald-50 dark:bg-emerald-950/30' : ''}>{['record_id', 'amount in local currency', 'quantity', 'G/L account', 'account type', 'transaction', 'total stock', 'Label'].map((field) => <td key={field} className="max-w-56 truncate px-3 py-2 tabular-nums" title={show(row[field])}>{show(row[field])}</td>)}</tr>)}</tbody>
        </table>
      </div>
      {evidence.source_rows_total > 10 && <Button className="mt-3" variant="outline" size="sm" onClick={() => setShowAll((value) => !value)}>{showAll ? 'İlk 10 satıra dön' : `Tüm dönen satırları aç (${formatInteger(evidence.source_rows.length)})`}</Button>}
      <details className="mt-3 min-w-0 rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Satırların tüm alanlarını aç</summary><div className="mt-3 flex min-w-0 flex-col gap-2">{rows.map((row, index) => <details key={String(row.record_id ?? index)} className="min-w-0 rounded border p-3"><summary className="cursor-pointer break-words text-sm">{show(row.record_id ?? `Satır ${index + 1}`)} · {Object.keys(row).length} alan</summary><dl className="mt-2 grid min-w-0 grid-cols-1 gap-x-4 sm:grid-cols-2">{Object.entries(row).map(([key, value]) => <div key={key} className="min-w-0 border-b py-1.5 text-sm"><dt className="text-xs text-muted-foreground">{labelFor(key)}</dt><dd className="break-words">{show(value)}</dd></div>)}</dl></details>)}</div></details>
      {evidence.source_rows_total > evidence.source_rows.length && <p className="mt-2 text-xs text-muted-foreground">Kanıt yanıtı {formatInteger(evidence.source_rows.length)} satır içeriyor; toplam kayıt daha fazladır.</p>}
    </div>
  </div>
}

function EvidencePanel({ documentId, version }: { documentId: string | null; version: ErpsimVersion }) {
  const state = useApi<ErpsimEvidence>(documentId ? erpsimEvidenceUrl(documentId, 'selected', version) : null)
  if (!documentId) return <div className="flex min-h-32 items-center justify-center border-t border-dashed text-sm text-muted-foreground"><span>Belge kanıtını açmak için örneklerden birini seçin.</span></div>
  if (state.error) return <ErrorBlock error={state.error} onRetry={state.reload} />
  if (!state.data) return <LoadingBlock rows={4} />
  return <Evidence key={`${version}:${documentId}`} evidence={state.data} />
}

export function TeacherDemoPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const params = new URLSearchParams(location.search)
  const allowed = ['v2', 'v3', 'v4', 'v5'] as const
  const requested = params.get('version')
  const version: ErpsimVersion = requested === 'v2' || requested === 'v3' || requested === 'v4' || requested === 'v5' ? requested : 'v4'
  const [outcome, setOutcome] = useState<ErpsimOutcome>('fp')
  const [selected, setSelected] = useState<string | null>(null)
  const reportState = useApi<ErpsimReport>(`/api/erpsim-context/report?version=${version}`)
  const examplesState = useApi<ErpsimExamplesPage>(erpsimExamplesUrl(outcome, 1, 5, 'selected', version))
  const versionPath = `/etiketli-erpsim?version=${version}`

  return <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-7 sm:px-6 lg:px-8">
    <header className="flex flex-wrap items-start justify-between gap-4 border-b-4 border-slate-900 pb-5">
      <div><div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-emerald-800"><FlaskConical className="size-4" aria-hidden />Yöntem gösterimi <span className="text-muted-foreground">/ SAP ERPsim</span></div><h1 className="mt-3 max-w-3xl text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">Bir muhasebe belgesini model kararından kaynağına izleyin.</h1><p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground">Önce deney kapsamı, sonra seçilmiş modelin ölçümü, ardından tek bir belgenin tahmini ve kaynak satırları.</p><div className="mt-4 flex flex-wrap items-center gap-2" role="group" aria-label="ERPsim sürümü">{allowed.map((item) => <Button key={item} size="sm" variant={item === version ? 'default' : 'outline'} aria-pressed={item === version} onClick={() => { setSelected(null); navigate({ pathname: '/hoca-demo', search: `?version=${item}` }) }}>ERPsim {item.toUpperCase()}</Button>)}</div></div>
      <Link to={versionPath} className="inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-medium hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">Tam deney raporu <ArrowUpRight className="size-4" aria-hidden /></Link>
    </header>

    {reportState.error && <ErrorBlock error={reportState.error} onRetry={reportState.reload} />}
    {!reportState.data && !reportState.error && <LoadingBlock rows={6} />}
    {!reportState.error && reportState.data && (() => {
      const report = reportState.data
      const metric = report.test.model_metrics[report.selected_model]
      const oofMetric = report.oof_metrics[report.selected_model]
      const priorOof = report.prior_oof
      if (!metric) return <div role="alert" className="rounded-lg border border-destructive p-4 text-sm"><CircleAlert className="mr-2 inline size-4" aria-hidden />Seçilen model için stres metriği raporda bulunamadı.</div>
      const target90 = oofMetric?.both_90_targets_met
      const chosen = OUTCOMES.find((item) => item.key === outcome)!
      return <>
        <ScopeStep version={version} report={report} />

        <section className="border-t-2 border-emerald-800 pt-5" aria-labelledby="model-title">
          <div className="grid min-w-0 grid-cols-1 gap-5 md:grid-cols-[10rem_minmax(0,1fr)]"><div><p className="font-mono text-xs tracking-[0.14em] text-emerald-800">ADIM 02 · MODEL</p><h2 id="model-title" className="mt-2 text-lg font-semibold">Ne kadar isabetli?</h2></div><div className="min-w-0">
            <div className="flex flex-wrap items-baseline justify-between gap-3"><div><p className="text-xs text-muted-foreground">OOF geliştirmede seçilen model</p><p className="mt-1 text-xl font-semibold">{report.selected_model}</p></div><span className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs"><Check className="size-3.5 text-emerald-700" aria-hidden />Eşik: {report.thresholds[report.selected_model] === undefined ? '–' : decimal(report.thresholds[report.selected_model])} · geliştirme verisi</span></div>
            <div className="mt-5 grid gap-5 border-y py-4 sm:grid-cols-2 lg:grid-cols-4">
              <MetricCard label="OOF precision" value={pct(oofMetric?.precision ?? null)} detail={oofMetric ? metricDetail(oofMetric, 'precision') : 'Metrik yok'} />
              <MetricCard label="OOF recall" value={pct(oofMetric?.recall ?? null)} detail={oofMetric ? metricDetail(oofMetric, 'recall') : 'Metrik yok'} />
              <MetricCard label="OOF AP" value={decimalOrDash(oofMetric?.average_precision)} detail="Geliştirme belgelerinde sıralama ölçümü" />
              <MetricCard label="Stres AP" value={decimalOrDash(metric.average_precision)} detail="Önceden görülmüş fraud_3 koşusu" />
            </div>
            <p className="mt-3 text-sm text-muted-foreground">Stres precision / recall: <strong className="text-foreground">{pct(metric.precision)} / {pct(metric.recall)}</strong> · {formatInteger(metric.tp)} TP · {formatInteger(metric.fp)} FP · {formatInteger(metric.fn)} FN · {formatInteger(metric.tn)} TN</p>
            <p className="mt-2 text-xs text-muted-foreground">Model skorları kalibre edilmiş hile olasılıkları değildir. AP, skor sıralamasını farklı eşiklerde özetler.</p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg border p-3 text-xs">
                <p className="font-semibold">OOF %90 hedefi</p>
                <p className="mt-1 text-muted-foreground">Seçili modelde precision ve recall ≥ %90, en az 3 TP.</p>
                <span className={`mt-2 inline-flex rounded px-2 py-1 font-medium ${target90 === true ? 'bg-emerald-100 text-emerald-900' : target90 === false ? 'bg-amber-100 text-amber-950' : 'bg-muted text-muted-foreground'}`}>{target90 === true ? 'Karşılandı' : target90 === false ? 'Karşılanmadı' : 'Raporlanmadı'}</span>
              </div>
              <div className="rounded-lg border p-3 text-xs">
                <p className="font-semibold">Önceki modele göre geliştirme kapısı</p>
                <p className="mt-1 text-muted-foreground">Seçili modelin OOF F1, AP ve TP sayısı önceki oldadvanced OOF seçimiyle karşılaştırılır; üretim onayı değildir.</p>
                <span className={`mt-2 inline-flex rounded px-2 py-1 font-medium ${report.promotion_eligible === true ? 'bg-emerald-100 text-emerald-900' : report.promotion_eligible === false ? 'bg-amber-100 text-amber-950' : 'bg-muted text-muted-foreground'}`}>{report.promotion_eligible === true ? 'Karşılandı' : report.promotion_eligible === false ? 'Karşılanmadı' : 'Raporlanmadı'}</span>
                {priorOof && oofMetric && <p className="mt-2 tabular-nums text-muted-foreground">OOF F1 / AP / TP: {decimalOrDash(oofMetric.f1)} / {decimalOrDash(oofMetric.average_precision)} / {formatInteger(oofMetric.tp)} · önceki {decimalOrDash(priorOof.f1)} / {decimalOrDash(priorOof.average_precision)} / {formatInteger(priorOof.tp)}</p>}
              </div>
            </div>
            <p className="mt-3 max-w-4xl text-xs leading-relaxed text-muted-foreground">Fraud 3, önceki çalışmada görülmüş ve yeniden kullanılmış bir stres koşusudur; kör test değildir. OOF geliştirme ölçümüyle karıştırılmamalıdır. Bu araştırma kapısı üretim uygunluğu göstermez.</p>
            <details className="mt-3 rounded-lg border px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Model seçimi ve eşik ayrıntısı</summary><dl className="mt-2 grid gap-x-5 sm:grid-cols-2">{Object.entries(report.protocol).map(([key, value]) => <div key={key} className="border-t py-2 text-xs"><dt className="font-medium text-muted-foreground">{labelFor(key)}</dt><dd className="mt-1 break-words">{show(value)}</dd></div>)}</dl></details>
          </div></div>
        </section>

        <section className="border-t-2 border-emerald-800 pt-5" aria-labelledby="examples-title">
          <div className="grid min-w-0 grid-cols-1 gap-5 md:grid-cols-[10rem_minmax(0,1fr)]"><div><p className="font-mono text-xs tracking-[0.14em] text-emerald-800">ADIM 03 · BELGE</p><h2 id="examples-title" className="mt-2 text-lg font-semibold">Kararı kayda bağlayın.</h2></div><div className="min-w-0">
            <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Belge sonuç türü">{OUTCOMES.map((item) => <Button key={item.key} variant={outcome === item.key ? 'default' : 'outline'} aria-pressed={outcome === item.key} onClick={() => { setOutcome(item.key); setSelected(null) }}><span className="font-mono">{item.short}</span>{item.label}<span className="tabular-nums opacity-75">{formatInteger(metric[item.key])}</span></Button>)}</div>
            <OutcomeSummary outcome={outcome} metric={metric} />
            {examplesState.error && <div className="mt-4"><ErrorBlock error={examplesState.error} onRetry={examplesState.reload} /></div>}
            {!examplesState.data && !examplesState.error && <div className="mt-4"><LoadingBlock rows={4} /></div>}
            {!examplesState.error && examplesState.data && <div className="mt-4 overflow-x-auto rounded-lg border">
              <table className="w-full min-w-[43rem] text-left text-sm"><thead className="bg-slate-900 text-white"><tr><th className="px-3 py-2 text-xs font-medium">Tür</th><th className="px-3 py-2 text-xs font-medium">Belge</th><th className="px-3 py-2 text-xs font-medium">Yayıncı senaryosu</th><th className="px-3 py-2 text-xs font-medium">Kaynak satır</th><th className="px-3 py-2 text-xs font-medium">Model kararı</th><th className="px-3 py-2 text-xs font-medium">Skor</th><th className="px-3 py-2 text-xs font-medium">İncele</th></tr></thead>
                <tbody className="divide-y">{examplesState.data.items.map((item) => <tr key={item.document_id} className={selected === item.document_id ? 'bg-emerald-50 dark:bg-emerald-950/30' : ''}><td className="px-3 py-2"><OutcomeBadge outcome={outcome} /></td><th scope="row" className="max-w-52 truncate px-3 py-2 font-medium" title={item.document_id}>{item.document_id}</th><td className="px-3 py-2">{item.positive_scenarios.join(', ') || '–'}</td><td className="px-3 py-2 tabular-nums">{formatInteger(item.source_rows)}</td><td className="px-3 py-2">{item.flag ? 'Alarm' : 'Alarm yok'}</td><td className="px-3 py-2 tabular-nums">{decimal(item.score)}</td><td className="px-3 py-2"><Button size="sm" variant={selected === item.document_id ? 'default' : 'outline'} aria-pressed={selected === item.document_id} onClick={() => setSelected(item.document_id)}><FileSearch aria-hidden />Aç</Button></td></tr>)}</tbody>
              </table>
              {examplesState.data.items.length === 0 && <p className="p-4 text-sm text-muted-foreground">Bu sonuç türü için örnek belge yok.</p>}
              <p className="border-t px-3 py-2 text-xs text-muted-foreground">İlk {formatInteger(examplesState.data.items.length)} örnek / {formatInteger(examplesState.data.total)} belge · {chosen.label}</p>
            </div>}
            {!examplesState.error && selected && <div className="mt-6 min-w-0"><EvidencePanel key={`${version}:${outcome}:${selected}`} documentId={selected} version={version} /></div>}
            <p className="mt-4 flex items-start gap-2 text-xs leading-relaxed text-muted-foreground"><RotateCcw className="mt-0.5 size-3.5 shrink-0" aria-hidden />Model kararı ile yayıncı etiketi ayrı gösterilir. Skor ve girdi değerleri kayıt izini sağlar; modelin neden bu kararı verdiğini kanıtlamaz. ERPsim sonucu gerçek şirket hilesi veya hukuki ihlal kanıtı değildir.</p>
          </div></div>
        </section>
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-xs text-muted-foreground"><span className="min-w-0 break-all">Analiz kimliği: {report.analysis_id}</span><Link to={versionPath} className="underline underline-offset-4">Tam raporda tüm adayları ve protokolü aç</Link></footer>
      </>
    })()}
  </main>
}
