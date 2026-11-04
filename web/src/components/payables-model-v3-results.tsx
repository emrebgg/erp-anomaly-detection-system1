import { useState } from 'react'
import { Link } from 'react-router-dom'

import { Loadable, Pagination, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

const VERSION = 'payables_model_v3'
const NAMES: Record<string, string> = { normal: 'Normal / geçerli istisna', invoice_repeat: 'Fatura tekrarı', payment_validity: 'Ödeme geçerliliği ve tekrarı', payment_balance: 'Fatura–ödeme bakiyesi', account_matching: 'Satıcı hesabı ve ödeme eşleşmesi', outside: 'Kapsam dışı anomali', insufficient_evidence: 'Yetersiz kanıt' }
const PROFILES: Record<string, string> = { base_catboost: 'Temel kaynak CatBoost', base_hgb: 'Temel kaynak HGB', rhythm_catboost: 'Geçmiş ritmi eklenen CatBoost', rhythm_hgb: 'Geçmiş ritmi eklenen HGB', v2_catboost_fixed: 'V2 CatBoost · orijinal eşik', v1_hgb_fixed: 'Güçlü V1 HGB · orijinal eşik', retained_v2: 'Korunan V2 finans modeli' }
const pct = (v: number | null) => v == null ? 'Ölçülmedi' : formatPercent(v, 2)
const points = (v: number) => (v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2, signDisplay: 'always' })
const cell = 'px-3 py-3 text-left align-top text-sm'
const header = 'px-3 py-2 text-left text-xs font-medium text-muted-foreground'
const selectClass = 'min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
type Interval = { mean: number; low: number; high: number; worlds: number }
type Summary = { target_precision: number | null; target_recall: number | null; average_precision: number | null; normal_alarms_per_1000: number; families: { id: string; typed_precision: number | null; typed_recall: number | null; average_precision: number | null }[]; capacities: { share: number; target_recall: number | null }[] }
type Report = { version: string; selected_profile: string; profiles: Record<string, Summary>; selection: { candidates: { profile: string; repeat_ap: number; target_ap: number }[] }; feature_ablations: Record<string, Record<string, Interval>>; paired_vs_strong_v1_hgb: Record<string, Interval>; feature_block_supported: Record<string, boolean>; acceptance_met: boolean; new_fit_count: number; unique_test_records: number; display_seed: number; prediction_lock_sha256: string; synthetic: boolean; system2_used: boolean; model_predicts_family: boolean; promoted: boolean }
type Case = { cohort: string; case_id: string; score: number; predicted_class: string; previous_class: string; actual_class: string }
type Cases = { version: string; prediction_lock_sha256: string; total: number; rows: Case[] }
type Packet = { version: string; packet_id: string; system2_used: boolean; system1: { selected_profile: string; predicted_class: string; target_score: number }; records: unknown[]; sequence_signals: Record<string, number>; numeric_explanation: { method: string; additivity_error: number; explained_class: string; alternative_class: string; features: { feature: string; value: number | null; contribution: number }[] }; retrieval: { complete_required_evidence_verified: boolean } }

function Handoff({ row, profile, onClose }: { row: Case; profile: string; onClose: () => void }) {
  const state = useApi<Packet>(`/api/payables-model-v3/system2-packet/${encodeURIComponent(row.cohort)}/${encodeURIComponent(row.case_id)}`)
  const mismatch = state.data && (state.data.version !== VERSION || state.data.system2_used !== false || state.data.system1.selected_profile !== profile || state.data.system1.predicted_class !== row.predicted_class)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('V3 kanıt paketi doğrulanamadı.') : state.error }
  return <Section title="System 2 için kayıt kanıtı" description={row.case_id}>
    <Button variant="outline" size="sm" onClick={onClose}>İncelemeyi kapat</Button>
    <Loadable state={checked} rows={4}>{(data) => <div className="mt-3 space-y-3" data-testid="scoped-model-v3-packet">
      <p className="text-sm">Tahmin: {NAMES[data.system1.predicted_class]} · hedef skoru {pct(data.system1.target_score)}. Bu skor kalibre edilmiş hile olasılığı değildir.</p>
      <p className="rounded-lg border p-3 text-sm">LLM çalıştırılmadı. Paket yayıncı cevaplarını içermez. Gösterilen kayıtlar bütün geçmiş göstergelerini açıklamak için yeterli olmayabilir; kanıt bütünlüğü doğrulanmadı.</p>
      <Button asChild size="sm"><Link to={`/satin-alma-inceleme?cohort=${encodeURIComponent(row.cohort)}&identity=${encodeURIComponent(row.case_id)}`}>Satın alma incelemesine aktar</Link></Button>
      <Button variant="outline" size="sm" onClick={() => { const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })); const a = document.createElement('a'); a.href = url; a.download = `${data.packet_id}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000) }}>Kanıt paketini indir</Button>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtları aç</summary><pre className="mt-3 max-h-96 overflow-auto bg-muted p-3 text-xs">{JSON.stringify(data.records, null, 2)}</pre></details>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Modelin sayısal katkıları</summary>
        <p className="my-3 text-xs text-muted-foreground">{data.numeric_explanation.method === 'native_tree_shap' ? 'Yerel TreeSHAP' : 'Sabit özellik sırasına bağlı yol katkısı; SHAP değildir'}. Açıklanan: {NAMES[data.numeric_explanation.explained_class]} ile {NAMES[data.numeric_explanation.alternative_class]} arasındaki ham sınıf skoru farkı. Hata nedeni veya hukuki kanıt değildir.</p>
        <div className="overflow-x-auto"><table className="w-full"><thead><tr><th className={header}>Gösterge</th><th className={header}>Değer</th><th className={header}>Katkı</th></tr></thead><tbody>{data.numeric_explanation.features.slice(0, 12).map(f => <tr key={f.feature}><td className={`${cell} max-w-80 break-all`}>{f.feature}</td><td className={cell}>{f.value?.toLocaleString('tr-TR', { maximumFractionDigits: 4 }) ?? 'Bilinmiyor'}</td><td className={cell}>{f.contribution.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</td></tr>)}</tbody></table></div>
      </details>
    </div>}</Loadable>
  </Section>
}

function Queue({ source, report }: { source: string; report: Report }) {
  const [family, setFamily] = useState('all')
  const [outcome, setOutcome] = useState('alarms')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Case | null>(null)
  const state = useApi<Cases>(`/api/payables-model-v3/cases?source=${source}&family=${family}&outcome=${outcome}&page=${page}&limit=8`)
  const mismatch = state.data && (state.data.version !== VERSION || state.data.prediction_lock_sha256 !== report.prediction_lock_sha256)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('V3 kayıt listesi doğrulanamadı.') : state.error }
  return <div className="space-y-4">
    <Section title="V3 kayıtlarını karşılaştır" description="Karşılaştırma aynı yeni test kayıtlarında, orijinal V2 modeliyle yapılır. Yayıncı etiketi yalnız değerlendirme için gösterilir. Liste eğitim tohumu 11'e aittir.">
      <div className="flex flex-wrap gap-3"><label className="flex flex-col gap-1 text-sm">Tahmin edilen aile<select className={selectClass} aria-label="V3 tahmin edilen aile" value={family} onChange={e => { setFamily(e.target.value); setPage(1); setSelected(null) }}><option value="all">Bütün tahminler</option>{Object.entries(NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label className="flex flex-col gap-1 text-sm">İnceleme sonucu<select className={selectClass} aria-label="V3 inceleme sonucu" value={outcome} onChange={e => { setOutcome(e.target.value); setPage(1); setSelected(null) }}><option value="alarms">Hedef alarmlar</option><option value="all">Bütün kayıtlar</option><option value="tp">Bulunan hedefler</option><option value="fn">Kaçırılan hedefler</option><option value="normal_fp">Normal kayıtlarda yanlış alarm</option><option value="outside_alarm">Kapsam dışı hedef alarmlar</option><option value="wrong_family">Alarm var, tür yanlış</option><option value="gained_type">V2'ye göre türü düzeltilenler</option><option value="lost_type">V2'ye göre türü bozulanlar</option><option value="gained">V2'ye göre yeni bulunanlar</option><option value="lost">V2'ye göre kaybedilenler</option></select></label></div>
      {source === 'finrca' && <p className="mt-3 text-xs text-muted-foreground">Finans modeli ve eşiği aynen korundu; bu kaynakta V2'ye göre kazanım/kayıp listeleri boş olacaktır.</p>}
      <Loadable state={checked} rows={5}>{data => <><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[44rem]"><thead><tr className="border-b"><th className={header}>Kayıt</th><th className={header}>Seçilen tahmin</th><th className={header}>Orijinal V2 tahmini</th><th className={header}>Yayıncı etiketi</th><th className={header}>Kanıt</th></tr></thead><tbody className="divide-y">{data.rows.map(row => <tr key={`${row.cohort}:${row.case_id}`}><td className={cell}><span className="block font-medium">{row.case_id}</span><span className="text-xs text-muted-foreground">{row.cohort}</span></td><td className={cell}>{NAMES[row.predicted_class]}</td><td className={cell}>{NAMES[row.previous_class]}</td><td className={cell}>{NAMES[row.actual_class]}</td><td className={cell}><Button variant="outline" size="sm" aria-label={`${row.case_id} V3 kanıtını aç`} onClick={() => setSelected(row)}>Kanıt paketi</Button></td></tr>)}</tbody></table></div>{data.rows.length === 0 && <p className="p-3 text-sm">Bu filtrede kayıt yok.</p>}<Pagination page={page} pageSize={8} total={data.total} onPage={n => { setPage(n); setSelected(null) }} /></>}</Loadable>
    </Section>
    {selected && <Handoff key={`${selected.cohort}:${selected.case_id}`} row={selected} profile={source === 'synb2b' ? report.selected_profile : 'retained_v2'} onClose={() => setSelected(null)} />}
  </div>
}

function Completed({ report }: { report: Report }) {
  const [source, setSource] = useState('synb2b')
  const current = report.profiles[source === 'synb2b' ? report.selected_profile : 'retained_v2']
  const methods = source === 'synb2b' ? Object.keys(PROFILES).filter(k => k !== 'retained_v2') : ['retained_v2']
  return <div className="space-y-4" data-testid="scoped-model-v3-results">
    <Section title="System 1 · geçmiş işlem ritmi deneyi" description="Aynı kayıtlar ve model ayarlarıyla ek geçmiş özelliklerinin katkısı ölçüldü. Profil geliştirme verisinde, eşikler ayrı kalibrasyon verisinde seçildi; test öncesinde donduruldu.">
      <div className="flex flex-wrap gap-2"><Badge variant="outline">{formatInteger(report.unique_test_records)} yeni sentetik test kaydı</Badge><Badge variant="outline">6 yeni eğitim · 3 eğitim tohumu</Badge><Badge variant="secondary">Seçilen: {PROFILES[source === 'synb2b' ? report.selected_profile : 'retained_v2']}</Badge></div>
      <label className="mt-4 flex max-w-sm flex-col gap-1 text-sm">Veri kaynağı<select className={selectClass} aria-label="V3 veri kaynağı" value={source} onChange={e => setSource(e.target.value)}><option value="synb2b">SynB2B · fatura işlem geçmişi</option><option value="finrca">FinRCA · korunan fatura–ödeme modeli</option></select></label>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[48rem]"><thead><tr className="border-b"><th className={header}>Sabit yöntem</th><th className={header}>Hedef precision</th><th className={header}>Hedef recall</th><th className={header}>Hedef AP</th><th className={header}>Tekrar · doğru türle recall</th><th className={header}>1.000 normalde yanlış alarm</th></tr></thead><tbody className="divide-y">{methods.map(k => { const m = report.profiles[k]; return <tr key={k}><th scope="row" className={cell}>{PROFILES[k]}{k === report.selected_profile && <Badge className="ml-2" variant="secondary">Seçildi</Badge>}</th><td className={cell}>{pct(m.target_precision)}</td><td className={cell}>{pct(m.target_recall)}</td><td className={cell}>{pct(m.average_precision)}</td><td className={cell}>{pct(m.families[0].typed_recall)}</td><td className={cell}>{m.normal_alarms_per_1000.toLocaleString('tr-TR', { maximumFractionDigits: 3 })}</td></tr> })}</tbody></table></div>
      <p className="mt-3 text-xs text-muted-foreground">Her değer beş test ağı ve üç eğitim tohumu ortalamasıdır; kayıt sayısı üçle çarpılmaz. Normal ve kapsam dışı hedef alarmları precision paydasına girer. {source === 'synb2b' ? 'Temel ve ek özellikli modeller aynı %92 kalibrasyon kuralına sahiptir; orijinal eşikli eski modellerin çalışma noktaları farklıdır.' : 'FinRCA için V3’te yeniden kalibrasyon yapılmadı; V2’de belirlenen model ve eşik aynen kullanıldı.'}</p>
      <p className="mt-3 rounded-lg border p-3 text-sm">{report.acceptance_met ? 'Önceden belirlenen V3 kabul koşulları karşılandı.' : 'Önceden belirlenen V3 kabul koşullarının tamamı karşılanmadı; başarısız koşullar sonuçta korunuyor.'} Sonuçlar sentetik üreticilere koşulludur. Bu tarihsel V3 deneyinde LLM kullanılmadı; yeni System 2 sonuçları yukarıdaki ayrı bölümde gösterilir. Gerçek şirket veya hukuki doğrulama yapılmadı.</p>
    </Section>
    {source === 'synb2b' && <Section title="Ek özellik grubunun ölçülen katkısı" description="Ek 16 özellik / aynı ayarlı temel model. Farklar yüzde puandır. Eğitim tohumları önce her ağda ortalandı; %95 bootstrap aralığı yalnız beş sentetik ağa koşulludur.">
      <div className="overflow-x-auto"><table className="w-full min-w-[40rem]"><thead><tr><th className={header}>Öğrenici</th><th className={header}>Tekrar AP farkı · %95 aralık</th><th className={header}>Doğru türle tekrar recall farkı</th><th className={header}>Özellik grubu için destek</th></tr></thead><tbody>{['catboost', 'hgb'].map(k => { const a = report.feature_ablations[k]; return <tr key={k}><th scope="row" className={cell}>{k === 'catboost' ? 'CatBoost' : 'HGB'}</th><td className={cell}>{points(a.repeat_ap.mean)} [{points(a.repeat_ap.low)}, {points(a.repeat_ap.high)}]</td><td className={cell}>{points(a.repeat_recall.mean)} [{points(a.repeat_recall.low)}, {points(a.repeat_recall.high)}]</td><td className={cell}>{report.feature_block_supported[k] ? 'Pozitif AP farkı desteklendi' : 'Pozitif AP farkı desteklenmedi'}</td></tr> })}</tbody></table></div>
      <p className="mt-3 text-xs text-muted-foreground">Seçilen profilin güçlü, orijinal eşikli V1 HGB'ye göre doğru türle tekrar recall farkı: {points(report.paired_vs_strong_v1_hgb.repeat_recall.mean)} puan; aralık [{points(report.paired_vs_strong_v1_hgb.repeat_recall.low)}, {points(report.paired_vs_strong_v1_hgb.repeat_recall.high)}]. Tek tek özelliklerin veya gerçek işletme davranışının nedensel etkisi ölçülmedi.</p>
      <details className="mt-3 rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Geliştirme verisindeki profil seçimi</summary><div className="mt-3 space-y-2 text-sm">{report.selection.candidates.map(c => <p key={c.profile}>{PROFILES[c.profile]} · tekrar AP {pct(c.repeat_ap)} · hedef AP {pct(c.target_ap)}</p>)}</div></details>
    </Section>}
    <Section title="Hata aileleri ve inceleme kapasitesi" description={source === 'synb2b' ? 'Yeni özellikler yalnız geçmiş fatura işlemleri için eklendi. Bu kaynakta ödeme aileleri ölçülmüyor.' : 'FinRCA birincil kaydı verilmiş geriye dönük vakalardır; bütün şirket defterinin taranması değildir. V2 modeli ve eşiği değişmedi.'}>
      <div className="overflow-x-auto"><table className="w-full"><thead><tr><th className={header}>Aile</th><th className={header}>Tür precision</th><th className={header}>Tür recall</th><th className={header}>AP</th></tr></thead><tbody>{current.families.map(f => <tr key={f.id}><th className={cell} scope="row">{NAMES[f.id]}</th><td className={cell}>{pct(f.typed_precision)}</td><td className={cell}>{pct(f.typed_recall)}</td><td className={cell}>{pct(f.average_precision)}</td></tr>)}</tbody></table></div>
      <p className="mt-3 text-sm">Bütün kayıt evreninin {current.capacities.map(c => `${pct(c.share)} kadarı incelendiğinde hedef yakalama ${pct(c.target_recall)}`).join('; ')}. Kapsam dışı kayıtlar önceden elenmedi. Gerçek veri veya uzman erişimi bu sentetik deneyin önkoşulu değildir.</p>
    </Section>
    <Queue key={source} source={source} report={report} />
  </div>
}

export function PayablesModelV3Results() {
  const state = useApi<Report>('/api/payables-model-v3/report')
  const mismatch = state.data && (state.data.version !== VERSION || state.data.synthetic !== true || state.data.system2_used !== false || state.data.model_predicts_family !== true || state.data.promoted !== false || !['base_catboost', 'base_hgb', 'rhythm_catboost', 'rhythm_hgb'].includes(state.data.selected_profile))
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('V3 deney sonucu doğrulanamadı.') : state.error }
  return <Loadable state={checked} rows={7}>{report => <Completed report={report} />}</Loadable>
}
