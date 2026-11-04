import { ArrowRight, Download, FileSearch, Scale } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/layout/app-shell'
import { PayablesModelResults } from '@/components/payables-model-results'
import { PayablesModelV2Results } from '@/components/payables-model-v2-results'
import { PayablesModelV3Results } from '@/components/payables-model-v3-results'
import { PayablesSystem2Results } from '@/components/payables-system2-results'
import { PayablesSystem2V2Results } from '@/components/payables-system2-v2-results'
import { PayablesSystem2ControlledResults } from '@/components/payables-system2-controlled-results'
import { Loadable, Pagination, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'
import { PILOT_VERSION, SOURCE_NAMES, type PilotCatalog, type PilotCase, type PilotCases, type PilotExplanation, type PilotReport, type PilotSource } from '@/lib/payables'
import { cn } from '@/lib/utils'

const pct = (value: number | null) => value == null ? 'Ölçülmedi' : formatPercent(value, 2)
const selectClass = 'min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const th = 'px-3 py-2 text-left text-xs font-medium text-muted-foreground'
const td = 'px-3 py-3 text-left align-top text-sm'

function CaseEvidence({ row, analysisId, onClose }: { row: PilotCase; analysisId: string; onClose: () => void }) {
  const state = useApi<PilotExplanation>(`/api/payables-pilot/explanation/${encodeURIComponent(row.cohort)}/${encodeURIComponent(row.case_id)}`)
  const mismatch = state.data && (state.data.version !== PILOT_VERSION || state.data.analysis_id !== analysisId || state.data.model_predicts_family !== false)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('Kayıt kanıtının kapsamı doğrulanamadı.') : state.error }
  return <Section title="Kayıt ve model kanıtı" description={`${row.cohort} · ${row.primary_entity_id}`}>
    <Button variant="outline" size="sm" onClick={onClose}>İncelemeyi kapat</Button>
    <Loadable state={checked} rows={5}>{({ evidence, legislation }) => <div className="mt-3 space-y-4" data-testid="payables-evidence">
      <div className="flex flex-wrap gap-2"><Badge variant="outline">{row.joint_catboost_alarm ? 'Model alarmı' : 'Model alarmı yok'}</Badge><Badge variant="secondary">Yayıncı etiketi: {evidence.actual_y ? 'Enjekte anomali' : 'Geçerli istisna / normal'}</Badge></div>
      <p className="text-sm">Model skoru {pct(evidence.score)} · dondurulmuş eşik {pct(evidence.threshold)}. Skor kalibre edilmiş hile olasılığı değildir.</p>
      <ul className="list-disc space-y-2 pl-5 text-sm">{evidence.observations.map((text, i) => <li key={i}>{text}</li>)}</ul>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtlar ve önceki fatura ilişkileri</summary><pre className="mt-3 max-h-96 overflow-auto rounded-md bg-muted p-3 text-xs">{JSON.stringify({ records: evidence.source_records, history: evidence.related_history }, null, 2)}</pre></details>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Skora en çok katkı veren 10 gösterge</summary>
        <p className="my-3 text-xs text-muted-foreground">Bu değerler model skorunun sayısal açıklamasıdır; hata nedeni veya hukuki ihlal kanıtı değildir.</p>
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className={th}>Gösterge</th><th className={th}>Değer</th><th className={th}>Katkı</th></tr></thead><tbody className="divide-y">{[...evidence.features].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 10).map((feature) => <tr key={feature.feature}><td className={cn(td, 'max-w-72 break-all')}>{feature.feature}</td><td className={td}>{feature.value == null ? 'Bilinmiyor' : feature.value.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</td><td className={td}>{feature.contribution.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</td></tr>)}</tbody></table></div>
      </details>
      <p className="rounded-lg bg-muted p-3 text-sm">{legislation.map((item) => item.id.toUpperCase()).join(' / ')}: hukuki değerlendirme yapılmadı. Gerekli alanlar ve doğrulama koşulları <Link className="underline underline-offset-4" to="/mevzuat">mevzuat kapsamındadır</Link>.</p>
    </div>}</Loadable>
  </Section>
}

function CaseQueue({ source, cohort, family, catalog, analysisId }: { source: PilotSource; cohort: string; family: string; catalog: PilotCatalog; analysisId: string }) {
  const [outcome, setOutcome] = useState('fn')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<PilotCase | null>(null)
  const url = `/api/payables-pilot/cases?source=${source}&cohort=${cohort}&family=${family}&outcome=${outcome}&page=${page}&limit=8`
  const state = useApi<PilotCases>(url)
  const mismatch = state.data && (state.data.version !== PILOT_VERSION || state.data.analysis_id !== analysisId)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('İnceleme listesinin kapsamı doğrulanamadı.') : state.error }
  const names = Object.fromEntries(catalog.families.map((item) => [item.id, item.name]))
  return <div className="space-y-4">
    <Section title="Deney kayıtlarını incele" description="Kontrol aileleri yayıncı etiketleriyle filtrelenir. Model yalnız alarm verir; hata türünü tahmin etmez. Normal kayıtlar belirli bir aileye atanmaz.">
      <label className="flex max-w-sm flex-col gap-1 text-sm">İnceleme sonucu<select aria-label="İnceleme sonucu" className={selectClass} value={outcome} onChange={(event) => { setOutcome(event.target.value); setPage(1); setSelected(null) }}>
        <option value="fn">Kaçırılan hedef anomaliler</option><option value="tp">Bulunan hedef anomaliler</option><option value="fp">Yanlış alarmlar · tüm normal kayıtlar</option><option value="tn">Alarm almayan normal kayıtlar</option><option value="all">Hedef anomaliler ve normal kayıtlar</option><option value="outside">Kapsam dışı senaryolar · ayrı görünüm</option>
      </select></label>
      {outcome === 'outside' && <p className="mt-2 text-sm text-muted-foreground">Bu görünümde kontrol ailesi filtresi uygulanmaz. Bu kayıtlar normal sayılmadı ve dar kapsam metriğine katılmadı.</p>}
      <Loadable state={checked} rows={5}>{(data) => <>
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[38rem] text-sm"><thead><tr className="border-b"><th className={th}>Kaynak kayıt</th><th className={th}>Yayıncı etiket grubu</th><th className={th}>Skor / karar</th><th className={th}>Kanıt</th></tr></thead><tbody className="divide-y">{data.rows.map((row) => <tr key={`${row.cohort}:${row.case_id}`}><td className={td}><span className="block font-medium">{row.primary_entity_id}</span><span className="block text-xs text-muted-foreground">{row.cohort}</span></td><td className={td}>{row.family ? names[row.family] : row.scope === 'outside' ? 'Kapsam dışı senaryo' : 'Geçerli istisna / normal'}</td><td className={td}><span className="block tabular-nums">{pct(row.joint_catboost_score)}</span><span className="text-xs text-muted-foreground">{row.joint_catboost_alarm ? 'Alarm' : 'Alarm yok'}</span></td><td className={td}><Button variant="outline" size="sm" onClick={() => setSelected(row)} aria-label={`${row.primary_entity_id} kaydını incele`}><FileSearch className="size-4" /> İncele</Button></td></tr>)}</tbody></table></div>
        {data.rows.length === 0 && <p className="p-3 text-sm text-muted-foreground">Bu filtrede kayıt bulunamadı.</p>}
        <Pagination page={page} pageSize={8} total={data.total} onPage={(next) => { setPage(next); setSelected(null) }} />
      </>}</Loadable>
    </Section>
    {selected && <CaseEvidence key={`${selected.cohort}:${selected.case_id}`} row={selected} analysisId={analysisId} onClose={() => setSelected(null)} />}
  </div>
}

function Results({ catalog, report }: { catalog: PilotCatalog; report: PilotReport }) {
  const [source, setSource] = useState<PilotSource>('finrca')
  const [cohort, setCohort] = useState('all')
  const [family, setFamily] = useState('all')
  const group = report.sources.find((item) => item.source === source)
  if (!group) return <p>Bu kaynağın sonuçları doğrulanamadı.</p>
  const candidate = group.models.joint_catboost
  return <div className="space-y-5" data-testid="payables-results">
    <div className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2">
      <label className="flex min-w-0 flex-col gap-1 text-sm font-medium">Veri kaynağı<select aria-label="Veri kaynağı" className={selectClass} value={source} onChange={(event) => { setSource(event.target.value as PilotSource); setCohort('all'); setFamily('all') }}>{Object.entries(SOURCE_NAMES).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
      <label className="flex min-w-0 flex-col gap-1 text-sm font-medium">İnceleme ağı<select aria-label="İnceleme ağı" className={selectClass} value={cohort} onChange={(event) => setCohort(event.target.value)}><option value="all">Üç ağ · birlikte incele</option>{catalog.cohorts[source].map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
      <p className="text-xs text-muted-foreground sm:col-span-2">Sonuç tabloları kaynağın üç ağını birlikte gösterir. Ağ seçimi yalnız aşağıdaki kayıt listesini daraltır.</p>
    </div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{catalog.families.map((item) => {
      const supported = item.labels[source].length > 0
      return <button key={item.id} type="button" disabled={!supported} aria-pressed={family === item.id} onClick={() => setFamily(family === item.id ? 'all' : item.id)} className={cn('rounded-lg border p-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-55', family === item.id ? 'border-primary bg-muted' : 'hover:bg-muted/50')}><span className="block text-sm font-semibold">{item.name}</span><span className="mt-2 block text-xs leading-relaxed text-muted-foreground">{item.question}</span><span className="mt-3 block text-xs font-medium">{supported ? family === item.id ? 'İnceleme filtresi seçili' : 'Bu ailedeki kayıtları incele' : 'Bu kaynakta ölçülmüyor'}</span></button>
    })}</div>
    <Section title="Dar kapsamda model karşılaştırması" description="Seçilen hedef pozitifler + kaynağın bütün normal vakaları. Kapsam dışı pozitifler bu precision/recall hesabına alınmaz; bütün akış başarısı değildir.">
      <div className="overflow-x-auto"><table className="w-full min-w-[40rem]"><thead><tr className="border-b"><th className={th}>Sabit model</th><th className={th}>Precision</th><th className={th}>Recall</th><th className={th}>AP</th><th className={th}>Yanlış alarm</th><th className={th}>Kaçırılan</th></tr></thead><tbody className="divide-y">{['joint_catboost', 'joint_hgb'].map((key) => { const m = group.models[key].metrics; return <tr key={key}><th scope="row" className={td}>{key === 'joint_catboost' ? 'Mevcut CatBoost adayı' : 'Aynı girdili güçlü HGB kontrolü'}</th><td className={td}>{pct(m.precision)}</td><td className={td}>{pct(m.recall)}</td><td className={td}>{pct(m.average_precision)}</td><td className={td}>{formatInteger(m.fp)}</td><td className={td}>{formatInteger(m.fn)}</td></tr> })}</tbody></table></div>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{formatInteger(candidate.metrics.positives)} hedef pozitif ve {formatInteger(candidate.metrics.normal)} normal kayıt değerlendirildi. {formatInteger(candidate.metrics.outside_cases)} kapsam dışı senaryo ayrı tutuldu; bunların {formatInteger(candidate.metrics.outside_alarms)} tanesi aday modelden alarm aldı. Model ve eşikler değiştirilmedi. Bunlar önceden görülmüş sentetik testlerin tanısal sonuçlarıdır.</p>
    </Section>
    <Section title="Kontrol ailesine göre yakalama" description="Aileler arası ortak bir yanlış alarmı tekrar saymamak için burada yalnız hedef pozitiflerin yakalanması gösterilir.">
      <div className="overflow-x-auto"><table className="w-full min-w-[34rem]"><thead><tr className="border-b"><th className={th}>Yayıncı etiket grubu</th><th className={th}>Bulunan / hedef</th><th className={th}>Aday recall</th><th className={th}>Kontrol recall</th></tr></thead><tbody className="divide-y">{catalog.families.map((item) => { const value = candidate.families.find((f) => f.id === item.id)!; const control = group.models.joint_hgb.families.find((f) => f.id === item.id)!; return <tr key={item.id}><th scope="row" className={td}>{item.name}</th><td className={td}>{value.measured ? `${formatInteger(value.found)} / ${formatInteger(value.positives)}` : 'Veri/etiket yok'}</td><td className={td}>{pct(value.recall)}</td><td className={td}>{pct(control.recall)}</td></tr> })}</tbody></table></div>
    </Section>
    <Section title="İnceleme kapasitesi ve iş yükü" description="Adayın bütün kaynak kayıtları ağ başına sıralanır. Kapsam dışı senaryolar kuyruktan önceden çıkarılmaz.">
      <div className="overflow-x-auto"><table className="w-full min-w-[34rem]"><thead><tr className="border-b"><th className={th}>Kapasite</th><th className={th}>İncelenen kayıt</th><th className={th}>Hedef yakalama</th><th className={th}>Normal kayıt</th><th className={th}>Kapsam dışı</th></tr></thead><tbody className="divide-y">{candidate.capacities.map((item) => <tr key={item.share}><th scope="row" className={td}>{formatPercent(item.share, 0)}</th><td className={td}>{formatInteger(item.reviewed)}</td><td className={td}>{formatInteger(item.target_found)} / {formatInteger(item.target_positives)} · {pct(item.target_detection)}</td><td className={td}>{formatInteger(item.normal_reviewed)}</td><td className={td}>{formatInteger(item.outside_reviewed)}</td></tr>)}</tbody></table></div>
      <p className="mt-3 text-xs text-muted-foreground">{source === 'finrca' ? 'FinRCA başlangıç kaydı verilmiş vaka listesidir; bu kapasite bütün şirket defterinin iş yükünü ölçmez.' : 'SynB2B tamamen sentetik işlem ağıdır; bu kapasite gerçek işletme iş yükünü doğrulamaz.'}</p>
    </Section>
    <CaseQueue key={`${source}:${cohort}:${family}`} source={source} cohort={cohort} family={family} catalog={catalog} analysisId={report.analysis_id} />
    <Section title="Veri ve kontrol eşlemesi" description="Alan adları kaynak şemasından gelir. Bir alanın bulunması hukuki doğrulama sağlandığı anlamına gelmez.">
      <div className="space-y-2">{catalog.families.map((item) => <details key={item.id} className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">{item.name}</summary><div className="mt-3 space-y-2 text-sm"><p>{item.fields[source].length ? item.fields[source].join(' · ') : 'Bu kaynakta ödeme/fatura ilişki tabloları yok; bu aile ölçülmedi.'}</p><p className="text-muted-foreground">{item.exception}</p><p className="break-all text-xs text-muted-foreground">Değerlendirme etiketleri: {item.labels[source].join(', ') || 'Yok'}</p></div></details>)}</div>
    </Section>
  </div>
}

function LegacyResults() {
  const catalog = useApi<PilotCatalog>('/api/payables-pilot/catalog')
  const report = useApi<PilotReport>('/api/payables-pilot/report')
  const catalogMismatch = catalog.data && (catalog.data.version !== PILOT_VERSION || catalog.data.model_predicts_family !== false || catalog.data.legal_validation !== false)
  const reportMismatch = report.data && (report.data.version !== PILOT_VERSION || report.data.new_blind_test !== false || report.data.synthetic !== true || report.data.contract_sha256 !== catalog.data?.contract_sha256)
  const checkedCatalog = { ...catalog, data: catalog.error || catalogMismatch ? undefined : catalog.data, error: catalogMismatch ? new Error('Kontrol kapsamı doğrulanamadı.') : catalog.error }
  const checkedReport = { ...report, data: report.error || reportMismatch ? undefined : report.data, error: reportMismatch ? new Error('Fatura–ödeme sonuçlarının kapsamı doğrulanamadı.') : report.error }
  return <Loadable state={checkedCatalog} rows={4}>{(definition) => <Loadable state={checkedReport} rows={6}>{(data) => <Results catalog={definition} report={data} />}</Loadable>}</Loadable>
}

export function PayablesPilotPage() {
  const [legacyOpen, setLegacyOpen] = useState(false)
  const [modelV1Open, setModelV1Open] = useState(false)
  const [modelV2Open, setModelV2Open] = useState(false)
  const [system2V1Open, setSystem2V1Open] = useState(false)
  const [system2V2Open, setSystem2V2Open] = useState(false)
  return <div className="flex min-w-0 flex-col gap-5">
    <PageHeader title="Fatura ve ödeme kontrolü" description="Muhasebe/finans bölümünde satıcı faturaları ve ilgili ödemeler. Kayıt ilişkilerini, bulunan anomalileri ve inceleme yükünü birlikte değerlendirin.">
      <Button variant="outline" asChild><Link to="/mevzuat"><Scale /> Mevzuat kapsamı</Link></Button>
      <Button variant="outline" asChild><a href="/api/payables-model-v3/report" download="fatura-odeme-model-v3.json"><Download /> Raporu indir</a></Button>
    </PageHeader>
    <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-muted/40 px-4 py-3 text-sm"><span className="font-medium">Satıcı faturası</span><ArrowRight className="size-4 text-muted-foreground" aria-hidden /><span>Ödeme ve bakiye</span><ArrowRight className="size-4 text-muted-foreground" aria-hidden /><span>Banka eşleşmesi</span><Badge variant="outline" className="sm:ml-auto">Geriye dönük araştırma</Badge></div>
    <p className="text-sm leading-relaxed text-muted-foreground">İki kaynak da sentetiktir. System 1 tespit ve tür tahmini yapar. System 2, kaynak kayıtları LLM ile yeniden değerlendirir; ölçülen etkisi aşağıdaki ayrı deneyde gösterilir. Anomali etiketi VUK/KDV/MASAK ihlali değildir; mevzuat doğrulaması ayrıca çalışma gerektirir.</p>
    <PayablesSystem2ControlledResults />
    <details className="rounded-lg border p-4" onToggle={(event) => setSystem2V2Open(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Önceki System 2 deneyi · V2 ve güncel açıklama</summary>{system2V2Open && <div className="mt-4"><PayablesSystem2V2Results /></div>}</details>
    <details className="rounded-lg border p-4" onToggle={(event) => setSystem2V1Open(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Önceki System 2 pilotu · V1</summary>{system2V1Open && <div className="mt-4"><PayablesSystem2Results /></div>}</details>
    <PayablesModelV3Results />
    <details className="rounded-lg border p-4" onToggle={(event) => setModelV2Open(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Önceki System 1 deneyi · V2</summary>{modelV2Open && <div className="mt-4"><PayablesModelV2Results /></div>}</details>
    <details className="rounded-lg border p-4" onToggle={(event) => setModelV1Open(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Önceki System 1 modeli · V1</summary>{modelV1Open && <div className="mt-4"><PayablesModelResults /></div>}</details>
    <details className="rounded-lg border p-4" onToggle={(event) => setLegacyOpen(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Önceki kapsam ayrımı · V1 tanısal sonuçlar</summary>{legacyOpen && <div className="mt-4"><LegacyResults /></div>}</details>
  </div>
}
