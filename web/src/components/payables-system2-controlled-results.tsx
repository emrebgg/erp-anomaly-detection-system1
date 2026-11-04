import { useState } from 'react'

import { ManualReview, VerdictView, type Detail } from '@/components/payables-system2-v2-results'
import { Loadable, Pagination, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'

const VERSION = 'payables_system2_controlled_v1'
const API = '/api/payables-system2-controlled'
const ARMS = { v2_full: 'Önceki komut · ilişkili kanıtlar', v3_full: 'Güçlendirilmiş komut · ilişkili kanıtlar', v3_primary: 'Güçlendirilmiş komut · yalnız ana kayıt' }
type Arm = keyof typeof ARMS
const SOURCES = { synb2b: 'SynB2B · işlem geçmişi', finrca: 'FinRCA · mutabakat vakaları' }
type SourceKey = keyof typeof SOURCES
const CLASSES: Record<string, string> = { normal: 'Normal', outside: 'Kapsam dışı', insufficient_evidence: 'Yetersiz kanıt', invoice_repeat: 'Fatura tekrarı', payment_validity: 'Ödeme geçerliliği', payment_balance: 'Ödeme bakiyesi', account_matching: 'Hesap eşleşmesi' }
type Metric = { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number; tn: number; families: { family: string; positives: number; precision: number | null; recall: number | null }[] }
type Methods = Record<'ml' | 'llm' | 'hybrid', Metric>
type Condition = { sample: Methods; population_estimates: Methods; quality: { records: number; validated_llm: number; template_fallback: number; abstentions: number }; changes: { recovered_targets: number; lost_targets: number; new_false_alarms: number } }
type Report = { version: string; id: string; run_id: string; provider: string; model: string; records: number; sources: Record<SourceKey, { records: number; target_counts: Record<string, number>; arms: Record<Arm, Condition> }>; semantic_validation: false; classification_promoted: false; new_world_test: false }
type Reports = { version: string; status: string; reports: Report[] }
type Progress = { version: string; runs: { run_id: string; records: number; evaluated: boolean; providers: { provider: string; completed: number; total: number; validated: number; locked: boolean }[] }[] }
type CaseRow = Detail['sample'] & { mode: string }
const selectClass = 'min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const th = 'px-3 py-2 text-left text-xs font-medium text-muted-foreground'
const td = 'px-3 py-3 text-left text-sm align-top'
const pct = (n: number | null) => n == null ? 'Hesaplanamadı' : formatPercent(n, 2)
const cls = (s: string | null | undefined) => s ? CLASSES[s] ?? s : 'Bilinmiyor'
const delta = (a: number | null, b: number | null) => a == null || b == null ? 'Hesaplanamadı' : `${a - b >= 0 ? '+' : ''}${((a - b) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2 })} puan`

function CaseDetail({ report, arm, row }: { report: Report; arm: Arm; row: CaseRow }) {
  const state = useApi<Detail>(`${API}/case/${encodeURIComponent(report.id)}/${encodeURIComponent(row.sample_id)}/${arm}`)
  const mismatch = state.data && (state.data.version !== VERSION || state.data.sample.sample_id !== row.sample_id || !state.data.reliability || !Array.isArray(state.data.evidence?.records))
  const checked = { ...state, data: mismatch || state.error ? undefined : state.data, error: mismatch ? new Error('Deney kaydı doğrulanamadı.') : state.error }
  return <Section title="Dondurulmuş deney yanıtı" description={`${row.sample_id} · ${ARMS[arm]}`}>
    <Loadable state={checked} rows={4}>{(detail) => <VerdictView detail={detail} arm="assisted" />}</Loadable>
    <ManualReview row={row} />
  </Section>
}

function Cases({ report, arm, source }: { report: Report; arm: Arm; source: SourceKey }) {
  const [outcome, setOutcome] = useState('all')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<CaseRow | null>(null)
  const state = useApi<{ rows: CaseRow[]; total: number }>(`${API}/cases?report_id=${encodeURIComponent(report.id)}&arm=${arm}&source=${source}&outcome=${outcome}`)
  return <div className="space-y-4">
    <Section title="Gerekçeleri kaynak kayıtlarıyla incele" description="Deney yanıtları sabittir. Yeni açıklama isteği ayrı tutulur ve ölçülen sonuçları değiştirmez.">
      <label className="flex max-w-sm flex-col gap-1 text-sm">Kontrollü deney vaka filtresi<select aria-label="Kontrollü deney vaka filtresi" className={selectClass} value={outcome} onChange={(event) => { setOutcome(event.target.value); setPage(1); setSelected(null) }}><option value="all">Bütün vakalar</option><option value="changed">Kararı değişenler</option><option value="missed">Kaçırılan hedefler</option></select></label>
      <Loadable state={state} rows={4}>{(data) => <>
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[54rem]"><thead><tr><th className={th}>Kayıt</th><th className={th}>Temel ML</th><th className={th}>LLM görüşü</th><th className={th}>Birleşik karar</th><th className={th}>Gerçek sınıf</th><th className={th}>Açıklama</th></tr></thead><tbody className="divide-y">{data.rows.slice((page - 1) * 8, page * 8).map((row) => <tr key={row.sample_id}><td className={td}><span className="block font-medium">{row.sample_id}</span><span className="text-xs text-muted-foreground">{row.cohort}</span></td><td className={td}>{cls(row.baseline_class)}</td><td className={td}>{row.mode === 'validated_llm' ? cls(row.llm_class) : 'LLM yanıtı doğrulanamadı'}</td><td className={td}>{cls(row.hybrid_class)}</td><td className={td}>{cls(row.actual_class)}</td><td className={td}><Button variant="outline" size="sm" onClick={() => setSelected(row)} aria-label={`${row.sample_id} deney kaydını incele`}>İncele</Button></td></tr>)}</tbody></table></div>
        {!data.total && <p className="py-3 text-sm text-muted-foreground">Bu filtrede vaka yok.</p>}
        <Pagination page={page} pageSize={8} total={data.total} onPage={(next) => { setPage(next); setSelected(null) }} />
      </>}</Loadable>
    </Section>
    {selected && <CaseDetail key={`${report.id}:${arm}:${selected.sample_id}`} report={report} arm={arm} row={selected} />}
  </div>
}

function Results({ reports }: { reports: Report[] }) {
  const [reportId, setReportId] = useState(reports[0].id)
  const [arm, setArm] = useState<Arm>('v3_full')
  const [source, setSource] = useState<SourceKey>('synb2b')
  const [estimates, setEstimates] = useState(false)
  const report = reports.find((r) => r.id === reportId) ?? reports[0]
  const group = report.sources[source]
  const condition = group.arms[arm]
  const scope = estimates ? 'population_estimates' : 'sample'
  const metrics = condition[scope]
  const amount = (n: number) => n.toLocaleString('tr-TR', { maximumFractionDigits: estimates ? 1 : 0 })
  return <div className="space-y-5" data-testid="system2-controlled-results">
    <div className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2 lg:grid-cols-4">
      <label className="flex min-w-0 flex-col gap-1 text-sm">Deney modeli<select aria-label="Deney modeli" className={selectClass} value={report.id} onChange={(e) => setReportId(e.target.value)}>{reports.map((r) => <option key={r.id} value={r.id}>{r.provider === 'evren' ? 'EVREN' : 'Yerel'} · {r.model}</option>)}</select></label>
      <label className="flex min-w-0 flex-col gap-1 text-sm">Deney koşulu<select aria-label="Deney koşulu" className={selectClass} value={arm} onChange={(e) => setArm(e.target.value as Arm)}>{Object.entries(ARMS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="flex min-w-0 flex-col gap-1 text-sm">Deney kaynağı<select aria-label="Deney kaynağı" className={selectClass} value={source} onChange={(e) => setSource(e.target.value as SourceKey)}>{Object.entries(SOURCES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="flex min-w-0 flex-col gap-1 text-sm">Ölçüm kapsamı<select aria-label="Kontrollü deney ölçüm kapsamı" className={selectClass} value={estimates ? 'weighted' : 'sample'} onChange={(e) => setEstimates(e.target.value === 'weighted')}><option value="sample">Örneklem · gerçek sayımlar</option><option value="weighted">Ağırlıklı keşifsel tahmin</option></select></label>
    </div>
    <Section title="Tespit sonuçları · aynı kayıtlar" description={`${group.records} kayıt / kaynak; toplam ${report.records} kayıt. LLM, ML hipotezini görür. Başarısız yanıtlar ölçümden çıkarılmaz.`} action={<Button variant="outline" size="sm" asChild><a href={`${API}/reports`} download="kontrollu-system2-sonuclari.json">Sonuçları indir</a></Button>}>
      {estimates && <p className="mb-3 rounded-lg bg-muted p-3 text-sm">Seçilme olasılığına göre ağırlıklandırılmış keşifsel tahmindir. Tam veri kümesinin LLM ölçümü veya istatistiksel üstünlük kanıtı değildir.</p>}
      <div className="overflow-x-auto"><table className="w-full min-w-[42rem]"><thead><tr><th className={th}>Yöntem</th><th className={th}>Precision</th><th className={th}>Recall</th><th className={th}>F1</th><th className={th}>TP</th><th className={th}>FP</th><th className={th}>FN</th><th className={th}>TN</th></tr></thead><tbody className="divide-y">{(['ml', 'llm', 'hybrid'] as const).map((key) => <tr key={key}><td className={td}>{({ ml: 'Temel ML', llm: 'LLM görüşü · ML hipoteziyle', hybrid: 'Birleşik · mevcut alarmlar korunur' })[key]}</td>{(['precision', 'recall', 'f1'] as const).map((k) => <td key={k} className={td}>{pct(metrics[key][k])}</td>)}{(['tp', 'fp', 'fn', 'tn'] as const).map((k) => <td key={k} className={td}>{amount(metrics[key][k])}</td>)}</tr>)}</tbody></table></div>
      <p className="mt-3 text-sm">Birleşik sistemin örneklemdeki etkisi: {condition.changes.recovered_targets} ek hedef, {condition.changes.new_false_alarms} yeni yanlış alarm, {condition.changes.lost_targets} kaybedilen hedef.</p>
      <div className="mt-3 flex flex-wrap gap-2"><Badge variant="outline">{condition.quality.validated_llm}/{condition.quality.records} LLM yanıtı kontrolleri geçti</Badge><Badge variant="secondary">{condition.quality.template_fallback} şablona dönüş</Badge><Badge variant="outline">{condition.quality.abstentions} geçerli yanıtta yetersiz kanıt</Badge></div>
      <p className="mt-2 text-xs text-muted-foreground">Atıf, sayı ve tarih kontrolleri anlam doğruluğunu kanıtlamaz. Kör insan değerlendirmesi henüz tamamlanmadı. Şablon gözlemleri LLM başarısı sayılmadı.</p>
      <details className="mt-4 rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Hata türüne göre birleşik sonuç</summary><div className="mt-2 overflow-x-auto"><table className="w-full"><thead><tr><th className={th}>Tür</th><th className={th}>{estimates ? 'Ağırlıklı hedef' : 'Hedef kayıt'}</th><th className={th}>Tür precision</th><th className={th}>Tür recall</th></tr></thead><tbody>{metrics.hybrid.families.map((f) => <tr key={f.family}><td className={td}>{cls(f.family)}</td><td className={td}>{amount(f.positives)}</td><td className={td}>{pct(f.precision)}</td><td className={td}>{f.positives ? pct(f.recall) : 'Hedef yok · ölçülemedi'}</td></tr>)}</tbody></table></div></details>
    </Section>
    <Section title="Komut ve kanıt karşılaştırması" description="Aynı model ve kayıtlarda ortak doğrulayıcı, tek onarım ve aynı üretim ayarları kullanıldı. Farklar betimseldir; anlamlılık testi yapılmadı.">
      <div className="overflow-x-auto"><table className="w-full min-w-[40rem]"><thead><tr><th className={th}>Karşılaştırma</th><th className={th}>Precision</th><th className={th}>Recall</th><th className={th}>F1</th></tr></thead><tbody>{([['Güçlendirilmiş komut − önceki komut', 'v3_full', 'v2_full'], ['İlişkili kanıtlar − yalnız ana kayıt', 'v3_full', 'v3_primary']] as const).flatMap(([name, a, b]) => (['llm', 'hybrid'] as const).map((method) => <tr key={`${name}:${method}`}><td className={td}>{name}<span className="block text-xs text-muted-foreground">{method === 'llm' ? 'LLM görüşü · ML hipoteziyle' : 'Birleşik karar'}</span></td>{(['precision', 'recall', 'f1'] as const).map((key) => <td className={td} key={key}>{delta(group.arms[a][scope][method][key], group.arms[b][scope][method][key])}</td>)}</tr>))}</tbody></table></div>
      <p className="mt-3 text-sm text-muted-foreground">Yalnız ana kayıt koşulunda ilişkili kayıt ve hesaplanmış olgu verilmez. Birleşimin ek alarm açma kuralı bu olguları gerektirdiğinden, kanıt farkı birleşim kuralının etkisini de içerir. LLM görüşleri yukarıda ayrıca gösterilir.</p>
      <p className="mt-2 text-xs text-muted-foreground">Kayıtlar önceki deneylerden ayrıdır; aynı sentetik dünyalardan seçilmiştir. Bağımsız yeni şirket veya yeni dünya testi yapılmadı. Sonuçlar temel modele otomatik uygulanmaz.</p>
    </Section>
    <Cases key={`${report.id}:${arm}:${source}`} report={report} arm={arm} source={source} />
  </div>
}

export function PayablesSystem2ControlledResults() {
  const reports = useApi<Reports>(`${API}/reports`)
  const progress = useApi<Progress>(`${API}/progress`)
  const mismatch = reports.data && (reports.data.version !== VERSION || !Array.isArray(reports.data.reports) || reports.data.reports.some((r) => r.version !== VERSION || r.classification_promoted !== false || r.semantic_validation !== false || r.new_world_test !== false))
  const checked = { ...reports, data: mismatch || reports.error ? undefined : reports.data, error: mismatch ? new Error('Kontrollü deney kapsamı doğrulanamadı.') : reports.error }
  return <Section title="System 2 · kontrollü komut ve kanıt deneyi" description="Ücretsiz EVREN ve yerel LLM: tespit katkısı, açıklama desteği ve başarısız yanıtlar birlikte ölçülür." action={<Button variant="outline" size="sm" onClick={() => { reports.reload(); progress.reload() }}>Durumu yenile</Button>}>
    <Loadable state={checked} rows={5}>{(data) => data.reports.length ? <Results key={data.reports.map((r) => r.id).join(':')} reports={data.reports} /> : <div className="space-y-3" data-testid="system2-controlled-progress">
      <p className="text-sm">Deney sürüyor. Her iki modelin bütün yanıtları kilitlendikten sonra değerlendirme etiketleri açılıp precision ve recall hesaplanacak.</p>
      <Loadable state={progress} rows={2}>{(status) => <div className="space-y-3">{status.runs.map((run) => <div key={run.run_id} className="rounded-lg border p-3"><p className="text-sm font-medium">{run.run_id} · {run.records} kayıt</p><div className="mt-2 flex flex-wrap gap-2">{run.providers.map((p) => <Badge variant="outline" key={p.provider}>{p.provider === 'evren' ? 'EVREN' : 'Yerel model'} · {p.completed}/{p.total} yanıt · {p.validated} kontrolleri geçti{p.locked ? ' · kilitlendi' : ''}</Badge>)}</div></div>)}</div>}</Loadable>
      <p className="text-xs text-muted-foreground">Bu ekranı açmak veya yenilemek model çağrısı başlatmaz.</p>
    </div>}</Loadable>
  </Section>
}
