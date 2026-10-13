import { useState } from 'react'
import { AlertTriangle, Database, FlaskConical } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Pagination, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApi } from '@/hooks/use-api'
import type { LabeledErpDiagnostics, LabeledErpDiagnosticsTable, LabeledErpEvidence, LabeledErpExamples, LabeledErpMetric, LabeledErpOutcome, LabeledErpReport, LabeledErpTable } from '@/lib/api'
import { formatInteger } from '@/lib/format'

const PAGE_SIZE = 20
const OUTCOMES: { value: LabeledErpOutcome; label: string }[] = [
  { value: 'fn', label: 'Kaçırılan pozitifler (FN)' },
  { value: 'fp', label: 'Yanlış alarmlar (FP)' },
  { value: 'tp', label: 'Bulunan pozitifler (TP)' },
  { value: 'tn', label: 'Doğru negatifler (TN)' },
]

function show(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–'
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function fieldName(value: string): string {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toLocaleUpperCase('tr-TR'))
}

function decimal(value: number, digits = 3): string {
  return value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

function optionalDecimal(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value) ? 'Ölçülemedi' : decimal(value)
}

function RecordFields({ values }: { values: Record<string, unknown> }) {
  return (
    <dl className="grid gap-x-5 sm:grid-cols-2">
      {Object.entries(values).map(([key, value]) => (
        <div key={key} className="min-w-0 border-b py-2 text-sm">
          <dt className="text-xs text-muted-foreground">{fieldName(key)}</dt>
          <dd className="break-words font-medium">{show(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function MetricGrid({ metrics }: { metrics: LabeledErpMetric }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {[
        ['Precision', metrics.precision], ['Recall', metrics.recall], ['F1', metrics.f1], ['Average precision', metrics.average_precision],
      ].map(([label, value]) => (
        <div key={String(label)} className="rounded-lg border p-3">
          <p className="text-xs text-muted-foreground">{label}</p>
          <p className="mt-1 text-lg font-semibold tabular-nums">{optionalDecimal(typeof value === 'number' ? value : null)}</p>
        </div>
      ))}
      <div className="col-span-2 text-xs text-muted-foreground sm:col-span-4">
        Eşik {decimal(metrics.threshold, 4)} · TP {formatInteger(metrics.tp)} · FP {formatInteger(metrics.fp)} · FN {formatInteger(metrics.fn)} · TN {formatInteger(metrics.tn)}
        {metrics.records !== undefined && <> · Satır {formatInteger(metrics.records)}</>}
      </div>
    </div>
  )
}

function TableReport({ table }: { table: LabeledErpReport['tables'][number] }) {
  const selected = table.model_metrics[table.selected_model]
  const name = table.table === 'accounting' ? 'Muhasebe kayıtları · BKPF/BSEG' : 'Değişiklik kayıtları · CDHDR/CDPOS'
  return (
    <div className="grid gap-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">Kaynak satırı</p><p className="mt-1 text-xl font-semibold">{formatInteger(table.source_rows)}</p></div>
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">Değerlendirme kapsamı</p><p className="mt-1 text-xl font-semibold">{formatInteger(table.scope_rows)}</p></div>
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">Test pozitifleri</p><p className="mt-1 text-xl font-semibold">{formatInteger(table.test_positives)} / {formatInteger(table.test_rows)}</p></div>
      </div>
      {selected && (
        <div>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold">Seçili model: {table.selected_model}</h3>
            <Badge variant="secondary">Yalnız şablon holdout testi</Badge>
          </div>
          <MetricGrid metrics={selected} />
        </div>
      )}
      <div>
        <h3 className="mb-2 text-sm font-semibold">Diğer model sonuçları</h3>
        <div className="grid gap-3 lg:grid-cols-3">
          {Object.entries(table.model_metrics).filter(([key]) => key !== table.selected_model).map(([key, metrics]) => (
            <div key={key} className="rounded-lg border p-3">
              <p className="mb-2 font-medium">{key}</p><MetricGrid metrics={metrics} />
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-lg bg-muted/40 p-3">
        <h3 className="text-sm font-semibold">Özellik örtüşmesi denetimi</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          Testte daha önce görülen özellik vektörleri: {formatInteger(table.feature_overlap.seen_test_rows)} satır; bunların pozitifleri: {formatInteger(table.feature_overlap.seen_test_positive_rows)}.
        </p>
        <div className="mt-3"><p className="mb-2 text-xs font-medium">Özellik vektörü daha önce görülmeyen test satırları</p><MetricGrid metrics={table.feature_overlap.novel_metrics} /></div>
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">Test şablonlarına göre</h3>
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Şablon</th><th className="px-3 py-2">Satır</th><th className="px-3 py-2">Pozitif</th><th className="px-3 py-2">Bulunan</th><th className="px-3 py-2">Kaçırılan</th></tr></thead>
            <tbody className="divide-y">{table.per_template.map((item) => <tr key={item.template_id}><th className="px-3 py-2 font-medium">{item.template_id}</th><td className="px-3 py-2">{formatInteger(item.rows)}</td><td className="px-3 py-2">{formatInteger(item.positives)}</td><td className="px-3 py-2">{formatInteger(item.detected)}</td><td className="px-3 py-2">{formatInteger(item.missed)}</td></tr>)}</tbody>
          </table>
        </div>
      </div>
      <p className="text-xs text-muted-foreground">{name}. Rakamlar üreticinin sentetik etiketlerine göre ölçülür; kurumsal gerçeklikte başarı ölçümü değildir.</p>
    </div>
  )
}

function DiagnosticErrorGroups({ title, breakdown }: { title: string; breakdown: LabeledErpDiagnosticsTable['errors_by_tcode'] }) {
  const groups = breakdown.groups.slice(0, 8)
  return (
    <div>
      <h4 className="mb-2 text-sm font-medium">{title}</h4>
      {!breakdown.available ? <p className="text-sm text-muted-foreground">Bu alan kaynak veride yok.</p> : groups.length === 0 ? <p className="text-sm text-muted-foreground">Hata grubu yok.</p> : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[25rem] text-left text-sm">
            <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Değer</th><th className="px-3 py-2">Hata satırı</th><th className="px-3 py-2">FP</th><th className="px-3 py-2">FN</th></tr></thead>
            <tbody className="divide-y">{groups.map((group) => <tr key={group.value}><th scope="row" className="px-3 py-2 font-medium">{group.value}</th><td className="px-3 py-2">{formatInteger(group.error_rows)}</td><td className="px-3 py-2">{formatInteger(group.false_positives)}</td><td className="px-3 py-2">{formatInteger(group.false_negatives)}</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function DiagnosticsTable({ item }: { item: LabeledErpDiagnosticsTable }) {
  const equivalence = item.feature_equivalence
  const name = item.table === 'accounting' ? 'Muhasebe' : 'Değişiklik'
  return (
    <div className="grid gap-4 rounded-lg border p-4">
      <div>
        <h3 className="font-semibold">{name}</h3>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <div className="rounded-md bg-muted/40 p-3"><p className="text-xs text-muted-foreground">Test satırı</p><p className="mt-1 font-semibold">{formatInteger(item.test_rows)}</p></div>
          <div className="rounded-md bg-muted/40 p-3"><p className="text-xs text-muted-foreground">Yanlış alarm (FP)</p><p className="mt-1 font-semibold">{formatInteger(item.false_positive_rows)}</p></div>
          <div className="rounded-md bg-muted/40 p-3"><p className="text-xs text-muted-foreground">Kaçırılan pozitif (FN)</p><p className="mt-1 font-semibold">{formatInteger(item.false_negative_rows)}</p></div>
        </div>
      </div>
      <div>
        <h4 className="mb-2 text-sm font-medium">Aynı özellik vektöründe zıt etiketler</h4>
        <div className="grid gap-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <p>Çakışan özellik sınıfı: <strong>{formatInteger(equivalence.classes_with_both_labels)}</strong></p>
          <p>Bu sınıflardaki satır: <strong>{formatInteger(equivalence.rows_in_conflicting_classes)}</strong></p>
          <p>Pozitif etiket: <strong>{formatInteger(equivalence.positive_rows_in_conflicts)}</strong></p>
          <p>Negatif etiket: <strong>{formatInteger(equivalence.negative_rows_in_conflicts)}</strong></p>
        </div>
        {equivalence.top_conflicting_groups.length > 0 && (
          <div className="mt-3">
            <p className="mb-2 text-xs text-muted-foreground">En büyük çakışan özellik grupları (en fazla 8)</p>
            <div className="grid gap-2 md:grid-cols-2">
              {equivalence.top_conflicting_groups.slice(0, 8).map((group, index) => (
                <div key={group.feature_group_id} className="rounded-md bg-muted/40 p-3 text-xs">
                  <p className="font-medium">Özellik grubu {index + 1}</p>
                  <p className="mt-1 text-muted-foreground">{formatInteger(group.rows)} satır · {formatInteger(group.positive_rows)} pozitif · {formatInteger(group.negative_rows)} negatif</p>
                  <p className="mt-1 break-words">{Object.entries(group.category_summary).map(([key, value]) => `${fieldName(key)}: ${show(value)}`).join(' · ')}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <DiagnosticErrorGroups title="Hatalar · TCODE" breakdown={item.errors_by_tcode} />
        <DiagnosticErrorGroups title="Hatalar · FNAME" breakdown={item.errors_by_fname} />
      </div>
      <div>
        <h4 className="mb-2 text-sm font-medium">Test şablonlarına göre FP / FN</h4>
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[30rem] text-left text-sm">
            <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Şablon</th><th className="px-3 py-2">Test satırı</th><th className="px-3 py-2">Pozitif</th><th className="px-3 py-2">FP</th><th className="px-3 py-2">FN</th></tr></thead>
            <tbody className="divide-y">{item.errors_by_template.map((group) => <tr key={group.template_id}><th scope="row" className="px-3 py-2 font-medium">{group.template_id}</th><td className="px-3 py-2">{formatInteger(group.test_rows)}</td><td className="px-3 py-2">{formatInteger(group.positives)}</td><td className="px-3 py-2">{formatInteger(group.false_positives)}</td><td className="px-3 py-2">{formatInteger(group.false_negatives)}</td></tr>)}</tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

function Diagnostics({ state }: { state: ReturnType<typeof useApi<LabeledErpDiagnostics>> }) {
  if (state.loading && !state.data) return <Section title="TEST hata teşhisi"><p className="text-sm text-muted-foreground">Teşhis raporu yükleniyor…</p></Section>
  if (state.error && !state.data) return <Section title="TEST hata teşhisi"><div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted-foreground">Ek teşhis raporu şu anda sunulamıyor.</p><button type="button" className="text-sm underline underline-offset-4" onClick={state.reload}>Yeniden dene</button></div></Section>
  if (!state.data) return null
  return (
    <Section title="TEST hata ve özellik çakışması" description={`Ebeveyn analiz ${state.data.parent_analysis_id}`}>
      <div className="grid gap-4">
        <Alert>
          <AlertTriangle aria-hidden />
          <AlertTitle>Yalnızca test sonrası teşhis</AlertTitle>
          <AlertDescription>Bu özet, dondurulmuş test skorları ve etiketleri üzerinde hata incelemesidir; model veya eşik seçimi test sonuçlarına göre yapılmadı. Aynı özellik vektörlerinde zıt etiketler gözlenebilir bir veri çakışmasıdır, fakat bu sayı erişilebilir recall için üst sınır değildir.</AlertDescription>
        </Alert>
        {state.data.tables.map((item) => <DiagnosticsTable key={item.table} item={item} />)}
      </div>
    </Section>
  )
}

function Evidence({ table, rowId }: { table: LabeledErpTable; rowId: string | null }) {
  const state = useApi<LabeledErpEvidence>(rowId ? `/api/labeled-erp/evidence/${table}/${encodeURIComponent(rowId)}` : null)
  if (!rowId) return <p className="text-sm text-muted-foreground">Kaydın ham alanlarını görmek için listeden bir satır seçin.</p>
  return (
    <Loadable state={state} rows={4}>
      {(item) => (
        <div className="flex flex-col gap-4">
          <Alert>
            <AlertTitle>Simülasyon etiketi · {item.truth.label_name}</AlertTitle>
            <AlertDescription>Üretici etiketi: {item.truth.label ? 'pozitif' : 'negatif'} · Model kararı: {item.prediction.predicted ? 'alarm' : 'alarm yok'} · skor {decimal(item.prediction.score, 5)} · eşik {decimal(item.prediction.threshold, 5)}.</AlertDescription>
          </Alert>
          <div><h3 className="mb-2 text-sm font-semibold">Model özellikleri</h3><RecordFields values={item.features} /></div>
          <details><summary className="cursor-pointer text-sm font-semibold">Kaynak satırın ham alanları</summary><div className="mt-2"><RecordFields values={item.raw_record} /></div></details>
          <p className="text-xs text-muted-foreground">Model: {item.prediction.model} · kaynak varyant etiketi: {item.truth.process_label ? 'fraud' : 'normal'}</p>
          <p className="text-xs text-muted-foreground">{item.scope}</p>
          <p className="text-xs text-muted-foreground">Analiz {item.analysis_id} · {item.table} · satır {item.row_id}</p>
        </div>
      )}
    </Loadable>
  )
}

export function LabeledErpPage() {
  const reportState = useApi<LabeledErpReport>('/api/labeled-erp/report')
  const diagnosticsState = useApi<LabeledErpDiagnostics>('/api/labeled-erp/diagnostics')
  const [table, setTable] = useState<LabeledErpTable>('accounting')
  const [outcome, setOutcome] = useState<LabeledErpOutcome>('fn')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const examplesUrl = `/api/labeled-erp/examples?table=${table}&outcome=${outcome}&page=${page}&page_size=${PAGE_SIZE}`
  const examplesState = useApi<LabeledErpExamples>(examplesUrl)
  const evidenceTable = table

  return (
    <>
      <PageHeader title="Etiketli SAP deneyi" description="System 1 için bağımsız, etiketli SAP IDES simülasyonu. Bu deneyin sonuçları ana gerçek veri ölçümlerinden ayrı tutulur." />
      <Alert>
        <FlaskConical aria-hidden />
        <AlertTitle>SAP IDES simülasyonu · doğrulanmış şirket hilesi verisi değil</AlertTitle>
        <AlertDescription>Etiketler yayımlanmış simülasyon varyantlarından gelir. Bu sayfadaki precision/recall yalnız ayrılmış şablonlardaki satır etiketlerine göre ölçülür; gerçek şirkette precision veya recall ölçülmedi.</AlertDescription>
      </Alert>
      <Loadable state={reportState} rows={5}>
        {(report) => (
          <>
            <Section title="Kaynak ve protokol" description={report.dataset.dataset}>
              <div className="grid gap-4 lg:grid-cols-[minmax(0,1.3fr)_minmax(18rem,1fr)]">
                <div className="flex flex-col gap-3">
                  <div className="flex items-center gap-2 text-sm"><Database className="size-4 text-muted-foreground" aria-hidden /><span>{report.dataset.origin}</span></div>
                  <div className="grid gap-2 text-sm sm:grid-cols-2"><p><span className="text-muted-foreground">Kaynak: </span>{report.dataset.dataset}</p><p><span className="text-muted-foreground">Lisans: </span><a className="underline underline-offset-4" href={report.dataset.license_url} target="_blank" rel="noreferrer">{report.dataset.license}</a></p><p><span className="text-muted-foreground">Kaynak commit: </span><a className="underline underline-offset-4" href={`${report.dataset.repository}/tree/${report.dataset.commit}`} target="_blank" rel="noreferrer"><code>{report.dataset.commit.slice(0, 12)}</code></a></p><p className="sm:col-span-2"><span className="text-muted-foreground">Etiket kapsamı: </span>{report.label_scope}</p></div>
                  <Alert variant="default"><AlertTriangle aria-hidden /><AlertTitle>Gerçek şirket performansı ölçülmedi</AlertTitle><AlertDescription>Gerçek precision: ölçülmedi · gerçek recall: ölçülmedi. Bu değerler sentetik test metriklerinden türetilemez.</AlertDescription></Alert>
                </div>
                <div className="rounded-lg border p-3">
                  <h3 className="mb-2 text-sm font-semibold">Şablon ayrımı</h3>
                  <p className="text-xs text-muted-foreground">Satırları değil iş vakası şablonlarını ayırır; yayımlanmış tekrarlar arasında doğrudan train/test karışmasını sınırlar.</p>
                  <dl className="mt-3 flex flex-col gap-2 text-sm"><div><dt className="text-xs text-muted-foreground">Eğitim</dt><dd>{report.split.train_templates.join(', ')}</dd></div><div><dt className="text-xs text-muted-foreground">Doğrulama</dt><dd>{report.split.validation_templates.join(', ')}</dd></div><div><dt className="text-xs text-muted-foreground">Test</dt><dd>{report.split.test_templates.join(', ')}</dd></div></dl>
                </div>
              </div>
            </Section>
            <div className="grid gap-5">{report.tables.map((item) => <Section key={item.table} title={item.table === 'accounting' ? 'Muhasebe kayıtları' : 'Değişiklik kayıtları'} description={item.table === 'accounting' ? 'BKPF/BSEG · yayımlanmış satır etiketleri' : 'CDHDR/CDPOS · değişiklik günlüğü satır etiketleri'}><TableReport table={item} /></Section>)}</div>
          </>
        )}
      </Loadable>
      <Diagnostics state={diagnosticsState} />
      <Section title="Etiketli örnek satırlar" description="Yanlış negatifleri ve yanlış alarmları inceleyin; her satırda ham kayıt, kullanılan özellikler, puan ve yayımlanmış etiket gösterilir." action={null}>
        <div className="mb-4 flex flex-wrap gap-3">
          <Select value={table} onValueChange={(value) => { setTable(value as LabeledErpTable); setPage(1); setSelected(null) }}>
            <SelectTrigger className="w-56" aria-label="SAP tablosu"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="accounting">Muhasebe · BKPF/BSEG</SelectItem><SelectItem value="changes">Değişiklik · CDHDR/CDPOS</SelectItem></SelectContent>
          </Select>
          <Select value={outcome} onValueChange={(value) => { setOutcome(value as LabeledErpOutcome); setPage(1); setSelected(null) }}>
            <SelectTrigger className="w-64" aria-label="Sonuç türü"><SelectValue /></SelectTrigger><SelectContent>{OUTCOMES.map((item) => <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>)}</SelectContent>
          </Select>
        </div>
        <Loadable state={examplesState} rows={3}>
          {(result) => (
            <>
              <div className="overflow-x-auto rounded-lg border">
                <table className="w-full min-w-[45rem] text-left text-sm">
                  <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-3 py-2">Satır</th><th className="px-3 py-2">Şablon</th><th className="px-3 py-2">Gerçek etiket</th><th className="px-3 py-2">Model kararı</th><th className="px-3 py-2">Skor</th></tr></thead>
                  <tbody className="divide-y">{result.items.map((row) => <tr key={row.row_id} className={`hover:bg-muted/40 ${selected === row.row_id ? 'bg-muted/50' : ''}`}><th scope="row" className="px-3 py-2 font-medium"><button type="button" aria-pressed={selected === row.row_id} onClick={() => setSelected(row.row_id)} className="rounded-sm text-left underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">{row.row_id}</button></th><td className="px-3 py-2">{row.template_id}</td><td className="px-3 py-2">{row.label ? 'Pozitif' : 'Negatif'}</td><td className="px-3 py-2">{row.predicted ? 'Alarm' : 'Alarm yok'}</td><td className="px-3 py-2 tabular-nums">{decimal(row.score, 5)}</td></tr>)}</tbody>
                </table>
                {result.items.length === 0 && <p className="p-4 text-sm text-muted-foreground">Bu sonuç türünde örnek kayıt yok.</p>}
              </div>
              <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={(next) => { setPage(next); setSelected(null) }} />
            </>
          )}
        </Loadable>
      </Section>
      <Section title="Kayıt kanıtı" description="Simülasyon satırının kaynak alanları ile model girdisini yan yana inceleyin.">
        <Evidence table={evidenceTable} rowId={selected} />
      </Section>
    </>
  )
}
