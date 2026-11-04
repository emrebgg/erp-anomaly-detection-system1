import { useState } from 'react'

import { Loadable, Pagination, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

const VERSION = 'payables_model_v2'
const NAMES: Record<string, string> = { normal: 'Normal / geçerli istisna', invoice_repeat: 'Fatura tekrarı', payment_validity: 'Ödeme geçerliliği ve tekrarı', payment_balance: 'Fatura–ödeme bakiyesi', account_matching: 'Satıcı hesabı ve ödeme eşleşmesi', outside: 'Kapsam dışı anomali', insufficient_evidence: 'Yetersiz kanıt' }
const PROFILES: Record<string, string> = { shared_catboost: 'Ortak CatBoost · 600 ağaç', specialist_catboost: 'Kaynak CatBoost · 600 ağaç', specialist_balanced_catboost: 'Sınıf ağırlıklı kaynak CatBoost', specialist_hgb: 'Kaynak HGB · 200 iterasyon', v1_context_catboost: 'Önceki V1 CatBoost · sabit', v1_context_hgb: 'Önceki V1 HGB · sabit' }
const pct = (value: number | null) => value == null ? 'Ölçülmedi' : formatPercent(value, 2)
const selectClass = 'min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const cell = 'px-3 py-3 text-left align-top text-sm'
const header = 'px-3 py-2 text-left text-xs font-medium text-muted-foreground'
type Summary = { target_precision: number | null; target_recall: number | null; average_precision: number | null; typed_macro_f1: number | null; decision_coverage: number | null; normal_false_alarms: number; outside_target_alarms: number; families: { id: string; typed_precision: number | null; typed_recall: number | null; average_precision: number | null }[]; capacities: { share: number; target_recall: number | null }[] }
type Delta = { mean: number; low: number; high: number; worlds: number }
type Report = { version: string; selected_profile: string; profiles: Record<string, Record<string, Summary>>; paired_deltas_vs_v1: Record<string, Record<string, Delta>>; selection: { candidates: { profile: string; mean_family_ap: number }[] }; prediction_lock_sha256: string; unique_test_records: number; fit_count: number; model_predicts_family: boolean; synthetic: boolean; system2_used: boolean; acceptance_met: boolean; display_seed: number }
type Case = { cohort: string; case_id: string; score: number; alarm: boolean; available: boolean; predicted_class: string; actual_class: string; previous_class: string }
type Cases = { version: string; prediction_lock_sha256: string; model_predicts_family: boolean; total: number; rows: Case[] }
type Packet = { version: string; packet_id: string; system2_used: boolean; system1: { selected_profile: string; predicted_class: string; target_alarm: boolean; target_score: number }; records: { table: string; record_id: string; role: string; fields: Record<string, unknown> }[]; observed_signals: string[]; numeric_explanation: { method: string; explained_class: string; alternative_class: string; additivity_error: number; features: { feature: string; contribution: number; value: number | null }[] }; retrieval: { truncated: unknown[]; complete_required_evidence_verified: boolean } }

function Handoff({ row, profile, onClose }: { row: Case; profile: string; onClose: () => void }) {
  const url = `/api/payables-model-v2/system2-packet/${encodeURIComponent(row.cohort)}/${encodeURIComponent(row.case_id)}`
  const state = useApi<Packet>(url)
  const mismatch = state.data && (state.data.version !== VERSION || state.data.system2_used !== false || state.data.system1.predicted_class !== row.predicted_class || state.data.system1.selected_profile !== profile)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('System 2 kanıt paketinin model kimliği doğrulanamadı.') : state.error }
  return <Section title="System 2 için kanıt paketi" description="LLM çalıştırılmaz. Bu paket model tahminini, kaynak kayıtları ve sayısal katkıları içerir; yayıncının doğru cevap etiketlerini içermez.">
    <div className="flex flex-wrap gap-2"><Button variant="outline" size="sm" onClick={onClose}>Paketi kapat</Button><Button variant="outline" size="sm" asChild><a href={url} download="system2-kanit-paketi.json">Paketi indir</a></Button></div>
    <Loadable state={checked} rows={5}>{(packet) => <div className="mt-3 space-y-4" data-testid="scoped-model-v2-packet">
      <div className="flex flex-wrap gap-2"><Badge>{NAMES[packet.system1.predicted_class]}</Badge><Badge variant="outline">{packet.records.length} kaynak kayıt</Badge><Badge variant="secondary">System 1 tahmini · doğrulanmış neden değil</Badge></div>
      <ul className="list-disc space-y-2 pl-5 text-sm">{packet.observed_signals.map((text, i) => <li key={i}>{text}</li>)}</ul>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtları aç</summary><div className="mt-3 space-y-3">{packet.records.map((r, i) => <div key={`${r.table}:${r.record_id}:${i}`}><p className="text-xs font-medium">{r.table} · {r.record_id}</p><pre className="mt-1 max-h-56 overflow-auto rounded-md bg-muted p-3 text-xs">{JSON.stringify(r.fields, null, 2)}</pre></div>)}</div></details>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Modelin sayısal katkıları</summary><p className="mt-3 text-xs font-medium">{packet.numeric_explanation.method === 'native_tree_shap' ? 'Gerçek modelden TreeSHAP katkıları' : 'Eğitim medyanından sabit özellik sırasıyla yol katkıları · SHAP değildir; sıraya bağlıdır'}</p><p className="my-3 text-xs text-muted-foreground">{NAMES[packet.numeric_explanation.explained_class]} ile {NAMES[packet.numeric_explanation.alternative_class]} sınıflarının ham skor farkı açıklanır. Bu, toplam hedef puanının veya hukuki gerekçenin açıklaması değildir.</p><div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className={header}>Gösterge</th><th className={header}>Değer</th><th className={header}>Katkı</th></tr></thead><tbody className="divide-y">{packet.numeric_explanation.features.slice(0, 10).map((f) => <tr key={f.feature}><td className={`${cell} max-w-72 break-all`}>{f.feature}</td><td className={cell}>{f.value == null ? 'Bilinmiyor' : f.value.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</td><td className={cell}>{f.contribution.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</td></tr>)}</tbody></table></div></details>
      <p className="rounded-lg bg-muted p-3 text-sm">Kaynaklar sınırlı ilişki taramasıyla getirildi; gerekli kanıtların tamamının bulunduğu doğrulanmadı. Anlamlandırma, eksik kanıt değerlendirmesi ve mevzuat gerekçelendirmesi System 2 aşamasında yapılacak.</p>
    </div>}</Loadable>
  </Section>
}

function Predictions({ source, report }: { source: string; report: Report }) {
  const [family, setFamily] = useState('all')
  const [outcome, setOutcome] = useState('alarms')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Case | null>(null)
  const state = useApi<Cases>(`/api/payables-model-v2/cases?source=${source}&family=${family}&outcome=${outcome}&page=${page}&limit=8`)
  const mismatch = state.data && (state.data.version !== VERSION || !state.data.model_predicts_family || state.data.prediction_lock_sha256 !== report.prediction_lock_sha256)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('Yeni model tahminleri raporla uyuşmuyor.') : state.error }
  return <div className="space-y-4">
    <Section title="Modelin tahmin ettiği türü incele" description="Aile filtresi modelin kendi tahminini kullanır. Yayıncı etiketi yalnız ayrı değerlendirme sütunundadır. İnceleme, deneyden önce belirlenen eğitim tohumu 11 modelini gösterir; tablolar üç tohum ortalamasıdır.">
      <div className="grid gap-3 sm:grid-cols-2"><label className="flex min-w-0 flex-col gap-1 text-sm">Tahmin edilen aile<select aria-label="Tahmin edilen aile" className={selectClass} value={family} onChange={(e) => { setFamily(e.target.value); setPage(1); setSelected(null) }}><option value="all">Bütün tahminler</option>{Object.entries(NAMES).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select></label><label className="flex min-w-0 flex-col gap-1 text-sm">V2 inceleme sonucu<select aria-label="V2 inceleme sonucu" className={selectClass} value={outcome} onChange={(e) => { setOutcome(e.target.value); setPage(1); setSelected(null) }}><option value="alarms">Hedef aile alarmları</option><option value="all">Bütün kayıtlar</option><option value="tp">Bulunan hedef anomaliler</option><option value="normal_fp">Normal kayıtlardaki yanlış alarmlar</option><option value="outside_alarm">Kapsam dışı vakalara verilen hedef alarmlar</option><option value="fn">Kaçırılan hedef anomaliler</option><option value="wrong_family">Bulunan ama türü yanlış tahmin edilenler</option><option value="gained">V1'e göre yeni yakalananlar</option><option value="lost">V1 yakalarken V2'nin kaçırdıkları</option><option value="gained_type">V1'e göre türü düzeltilenler</option><option value="lost_type">V1'e göre türü bozulanlar</option></select></label></div>
      <Loadable state={checked} rows={5}>{(data) => <><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[40rem]"><thead><tr className="border-b"><th className={header}>Kayıt</th><th className={header}>Model tahmini</th><th className={header}>Önceki V1 tahmini</th><th className={header}>Yayıncı etiketi · değerlendirme</th><th className={header}>Hedef skoru</th><th className={header}>Kanıt</th></tr></thead><tbody className="divide-y">{data.rows.map((row) => <tr key={`${row.cohort}:${row.case_id}`}><td className={cell}><span className="block font-medium">{row.case_id}</span><span className="block text-xs text-muted-foreground">{row.cohort}</span></td><td className={cell}>{NAMES[row.predicted_class]}</td><td className={cell}>{NAMES[row.previous_class]}</td><td className={cell}>{NAMES[row.actual_class]}</td><td className={cell}>{pct(row.score)}</td><td className={cell}><Button variant="outline" size="sm" onClick={() => setSelected(row)} aria-label={`${row.case_id} System 2 paketini aç`}>Kanıt paketi</Button></td></tr>)}</tbody></table></div>{data.rows.length === 0 && <p className="p-3 text-sm text-muted-foreground">Bu filtrede kayıt yok.</p>}<Pagination page={page} pageSize={8} total={data.total} onPage={(n) => { setPage(n); setSelected(null) }} /></>}</Loadable>
    </Section>
    {selected && <Handoff key={`${selected.cohort}:${selected.case_id}`} row={selected} profile={report.selected_profile} onClose={() => setSelected(null)} />}
  </div>
}

function Completed({ report }: { report: Report }) {
  const [source, setSource] = useState('synb2b')
  const candidate = report.profiles[report.selected_profile][source]
  const previous = report.profiles.v1_context_catboost[source]
  const delta = report.paired_deltas_vs_v1[source].repeat_typed_recall
  const points = (v: number) => (100 * v).toLocaleString('tr-TR', { maximumFractionDigits: 2, signDisplay: 'always' })
  return <div className="space-y-4" data-testid="scoped-model-v2-results">
    <Section title="System 1 · kaynak modelleri ve fatura tekrarı" description="Ortak model, kaynak modelleri ve nadir sınıf ağırlığı aynı girdilerde karşılaştırıldı. Kullanılan profil yalnız geliştirme verisinde seçildi; yeni test sonrasında değiştirilmedi.">
      <div className="flex flex-wrap items-center gap-2"><Badge variant="outline">{formatInteger(report.unique_test_records)} yeni sentetik test kaydı</Badge><Badge variant="outline">{report.fit_count} eğitim · üç eğitim tohumu</Badge><Badge variant="secondary">Seçilen: {PROFILES[report.selected_profile]}</Badge><Badge variant="secondary">Gerçek veri / uzman erişimi önkoşul değil</Badge></div>
      <label className="mt-4 flex max-w-sm flex-col gap-1 text-sm">V2 veri kaynağı<select aria-label="V2 veri kaynağı" className={selectClass} value={source} onChange={(event) => setSource(event.target.value)}><option value="synb2b">SynB2B · işlem geçmişi</option><option value="finrca">FinRCA · fatura–ödeme vakaları</option></select></label>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[38rem]"><thead><tr className="border-b"><th className={header}>Sabit yöntem</th><th className={header}>Hedef precision</th><th className={header}>Hedef recall</th><th className={header}>AP</th><th className={header}>Tür macro F1</th><th className={header}>Karar kapsamı</th></tr></thead><tbody className="divide-y">{Object.entries(PROFILES).map(([key, label]) => { const m = report.profiles[key][source]; return <tr key={key}><th className={cell} scope="row">{label}{key === report.selected_profile && <Badge className="ml-2" variant="secondary">Geliştirmede seçildi</Badge>}</th><td className={cell}>{m.target_precision == null && m.target_recall === 0 ? 'Alarm yok' : pct(m.target_precision)}</td><td className={cell}>{pct(m.target_recall)}</td><td className={cell}>{pct(m.average_precision)}</td><td className={cell}>{pct(m.typed_macro_f1)}</td><td className={cell}>{pct(m.decision_coverage)}</td></tr> })}</tbody></table></div>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">Değerler kaynak başına beş yeni test ağı ve üç eğitim tohumu ortalamasıdır. Aynı kayıtlar üç kez sayılmaz. Hedef precision, normal yanlış alarmları ve kapsam dışı hedef alarmlarını içerir. Tür macro F1, kaynakta bulunan normal ve kapsam dışı sınıfları da içerir.</p>
      <p className="mt-2 text-xs text-muted-foreground">Seçilen modelin ağ başına ortalama normal yanlış alarmı {candidate.normal_false_alarms.toLocaleString('tr-TR', { maximumFractionDigits: 2 })}; kapsam dışı hedef alarmı {candidate.outside_target_alarms.toLocaleString('tr-TR', { maximumFractionDigits: 2 })}. Gerçek veri veya uzman erişimi bu sentetik deneyin önkoşulu değildir.</p>
      <p className="mt-3 rounded-lg border p-3 text-sm">{report.acceptance_met ? 'Önceden tanımlanan V2 kabul koşulları karşılandı. Sonuç sentetik üreticilere koşulludur.' : 'Önceden tanımlanan V2 kabul koşullarının tamamı karşılanmadı; eksikler araştırma sonucunda korunuyor.'} Gerçek işletme veya hukuki doğrulama yapılmadı; System 2 / LLM sonraki aşamadır.</p>
    </Section>
    <Section title="Fatura tekrarı · önceki modele göre değişim" description="Anomaliyi bulmanın yanında doğru aileyle sınıflandırma ölçülür. Karşılaştırma aynı yeni kayıtlarda sabit V1 CatBoost ile yapılır.">
      <div className="flex flex-wrap gap-4"><p className="rounded-lg border px-4 py-3 text-sm">Önceki tür recall: <strong>{pct(previous.families[0].typed_recall)}</strong></p><p className="rounded-lg border px-4 py-3 text-sm">Seçilen tür recall: <strong>{pct(candidate.families[0].typed_recall)}</strong></p><p className="rounded-lg border px-4 py-3 text-sm">Değişim: <strong>{points(delta.mean)} puan</strong></p></div>
      <p className="mt-3 text-xs text-muted-foreground">Eşleşmiş {delta.worlds} test ağı üzerinden %95 bootstrap aralığı: {points(delta.low)} ile {points(delta.high)} puan. Önce eğitim tohumları ortalanır. Bu, sabit sentetik üreticiye koşullu bir aralıktır; gerçek şirket belirsizliği değildir.</p>
    </Section>
    <Section title="Geliştirme verisinde model seçimi" description="Bu değerler profil seçimi için kullanılan, bilinen V1 kalibrasyon ağlarından gelir. Yeni test sonuçlarından ayrı gösterilir; kaynaklar ve desteklenen hedef aileler eşit ağırlıklıdır."><div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className={header}>Profil</th><th className={header}>Geliştirme aile AP</th></tr></thead><tbody className="divide-y">{report.selection.candidates.map((c) => <tr key={c.profile}><td className={cell}>{PROFILES[c.profile]}</td><td className={cell}>{pct(c.mean_family_ap)}</td></tr>)}</tbody></table></div>
    </Section>
    <Section title="Modelin aileyi doğru tahmin etme başarısı" description="Bir hedef anomaliye alarm verilmesi ile doğru hata ailesinin tahmin edilmesi ayrı ölçülür.">
      <div className="overflow-x-auto"><table className="w-full min-w-[30rem]"><thead><tr className="border-b"><th className={header}>Aile</th><th className={header}>Tür precision</th><th className={header}>Tür recall</th></tr></thead><tbody className="divide-y">{candidate.families.map((f) => <tr key={f.id}><th className={cell} scope="row">{NAMES[f.id]}</th><td className={cell}>{pct(f.typed_precision)}</td><td className={cell}>{pct(f.typed_recall)}</td></tr>)}</tbody></table></div>
      <p className="mt-3 text-xs text-muted-foreground">SynB2B'de ödeme dağıtımı/bakiye aileleri desteklenmez. Model desteklenmeyen bir sınıfı en olası seçerse kayıt normal yapılmaz; “yetersiz kanıt” sonucu verilir.</p>
    </Section>
    <Section title="Sınırlı inceleme kapasitesinde hedef yakalama" description="Bütün kaynak kayıtları skorla sıralanır; sabit alarm eşiğinden bağımsız olarak ilk %1 / %5 incelenir. Kapsam dışı senaryolar kuyruktan önceden çıkarılmaz."><div className="flex flex-wrap gap-4">{candidate.capacities.map((c) => <p key={c.share} className="rounded-lg border px-4 py-3 text-sm"><span className="font-medium">{formatPercent(c.share, 0)} kapasite</span><span className="ml-3">{pct(c.target_recall)} hedef yakalama</span></p>)}</div><p className="mt-3 text-xs text-muted-foreground">{source === 'finrca' ? 'FinRCA, başlangıç kaydı verilmiş 2.250 vakalık test ağıdır; bütün şirket defteri değildir. 700 hedef varken %5 kapasite 113 vakadır ve en fazla %16,14 hedef yakalanabilir.' : 'SynB2B sentetik işlem ağıdır; bu kapasite gerçek işletme iş yükünü doğrulamaz.'}</p></Section>
    <Predictions key={source} source={source} report={report} />
  </div>
}

export function PayablesModelV2Results() {
  const state = useApi<Report>('/api/payables-model-v2/report')
  const mismatch = state.data && (state.data.version !== VERSION || !state.data.model_predicts_family || !state.data.synthetic || state.data.system2_used !== false)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('System 1 V2 raporu doğrulanamadı.') : state.error }
  return <Loadable state={checked} rows={6}>{(report) => <Completed report={report} />}</Loadable>
}
