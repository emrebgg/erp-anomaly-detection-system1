import { useState } from 'react'
import { Loadable, Section } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatPercent } from '@/lib/format'
import { invoiceFeatureLabels } from '@/lib/invoice-feature-labels'
import { finrcaFeatureLabels } from '@/lib/finrca-feature-labels'

const base = '/api/research/joint-finance-v2'
const version = 'joint_finance_v2'
type Model = { model_sha256: string; threshold: number }
type Metric = { precision: number | null; recall: number; average_precision: number; tp: number; fp: number; fn: number }
type Result = Model & { metrics: Metric; abstained_cases: number }
type Cohort = { kind: string; seed: number; cases: number; positives: number; methods: Record<string, Result> }
type Report = { version: string; features: string[]; models: Record<string, Model>; previous_models: Record<string, Model>; cohorts: Cohort[]; success: boolean; comparison_target_met: boolean; promoted: boolean; equal_world_ap_delta_vs_hgb: number }
type Row = { case_id: string; primary_entity_type: string; score: number; y: number; alarm: boolean; previous_alarm: boolean }
type Cases = Model & { version: string; cohort: string; total: number; rows: Row[] }
type Reason = Model & { version: string; cohort: string; case_id: string; score: number; additivity_error: number; features: { feature: string; value: number | null; contribution: number }[]; observations: string[]; source_records: Record<string, unknown>[]; related_history: { reasons: string[]; record: Record<string, unknown> }[] }
const percent = (n: number | null) => n === null ? 'Tanımsız' : formatPercent(n, 2)
const same = (value: Model | undefined, model: Model | undefined) => !!model && !!value && value.model_sha256 === model.model_sha256 && value.threshold === model.threshold
const filters = [['new_tp', 'Ek doğru tespitler'], ['lost_tp', 'Kaybedilen tespitler'], ['new_fp', 'Ek yanlış alarmlar'], ['removed_fp', 'Azalan yanlış alarmlar'], ['fp', 'Tüm yanlış alarmlar'], ['fn', 'Tüm kaçırılanlar'], ['all', 'Tüm kayıtlar']]
const recordLabels: Record<string, string> = {
  transaction_id: 'İşlem', timestamp: 'İşlem zamanı', buyer_id: 'Alıcı', supplier_id: 'Satıcı',
  amount: 'Tutar', payment_terms_days: 'Vade · gün', supplier_bank_account: 'Satıcı hesabı',
  supplier_category: 'Satıcı kategorisi', buyer_country: 'Alıcı ülkesi',
  invoice_id: 'Fatura', invoice_number: 'Fatura numarası', po_id: 'Sipariş', invoice_total: 'Fatura toplamı',
  po_total: 'Sipariş toplamı', currency: 'Para birimi', invoice_date: 'Fatura tarihi', due_date: 'Vade tarihi',
  status: 'Durum', vendor_id: 'Satıcı', po_date: 'Sipariş tarihi', payment_id: 'Ödeme',
  payment_amount: 'Ödeme tutarı', payment_currency: 'Ödeme para birimi', payment_date: 'Ödeme tarihi',
  payment_status: 'Ödeme durumu', settlement_status: 'Hesaplaşma durumu', reference_number: 'Referans',
  bank_transaction_id: 'Banka işlemi', direction: 'Yön', transaction_date: 'İşlem tarihi',
  posted_date: 'Kayıt tarihi', payment_reference: 'Ödeme referansı', journal_id: 'Muhasebe fişi',
  journal_line_id: 'Fiş satırı', source_transaction_id: 'Bağlı işlem', debit: 'Borç', credit: 'Alacak',
  posting_date: 'Muhasebe tarihi', accounting_period: 'Muhasebe dönemi',
}
const recordValue = (key: string, value: unknown) => value === null || value === '' ? 'Bilinmiyor' : key === 'timestamp' && typeof value === 'number'
  ? new Date(value * 1000).toLocaleString('tr-TR', { timeZone: 'UTC', dateStyle: 'medium', timeStyle: 'short' }) + ' UTC'
  : String(value)
const fieldName = (name: string) => {
  if (name === 'context_observed') return 'Banka ve fatura geçmişi gözlendi'
  if (name === 'relations_observed') return 'İlişkisel tablolar gözlendi'
  if (name.startsWith('relation__')) return finrcaFeatureLabels[name.slice(10)] || name
  const short = name.replace(/^(context|history)__/, '')
  return (invoiceFeatureLabels[short] || short) + (name.startsWith('context__') ? ' · ek geçmiş' : '')
}

export function JointFinanceV2Results() {
  const state = useApi<Report>(base)
  return <Section title="Satın alma modeli · ek geçmiş bilgisinin etkisi" description="Yeni ve önceki ortak model, aynı yeni kayıtlar üzerinde. Her yöntem bütün kaynaklarda kendi sabit modelini ve tek eşiğini kullanır.">
    <Loadable state={state}>{data => {
      const model = data.models?.joint_catboost
      const invalid = data.version !== version || !model || data.features?.length !== 232 || data.promoted !== false || data.cohorts?.length !== 6 || data.cohorts.some(c =>
        ['joint_catboost', 'joint_hgb'].some(m => !same(c.methods?.[m], data.models[m])) ||
        ['joint_catboost', 'joint_hgb'].some(m => !same(c.methods?.['v1_' + m], data.previous_models?.[m])))
      if (invalid) return <p role="alert">V2 model kimliği veya deney kapsamı doğrulanamadı. Sonuçlar gösterilmiyor.</p>
      return <div className="space-y-4">
        <p className="text-sm">İki veri kaynağı da <strong>sentetik ve etiketli</strong>. FinRCA’da başlangıç kaydı verilmiş satın alma/ödeme vakaları incelenir. Bu sonuç bütün ERP veya gerçek şirket başarısı değildir.</p>
        <p className="rounded-lg border p-3 text-sm">Her test grubunda precision ve recall ≥%90 hedefi: <strong>{data.success ? 'sağlandı' : 'sağlanmadı'}</strong>. Güçlü HGB kontrolüne ortalama AP farkı: <strong>{(data.equal_world_ap_delta_vs_hgb * 100).toFixed(2)} yüzde puan</strong>; +1 puan hedefi {data.comparison_target_met ? 'sağlandı' : 'sağlanmadı'}. Üretim modeli değiştirilmedi.</p>
        <div className="overflow-x-auto"><table className="w-full min-w-[48rem] text-left text-sm" aria-label="V2 aynı testte model karşılaştırması"><caption className="mb-2 text-left">P: alarmların doğruluğu · R: anomalilerin yakalanma oranı. Yanlış alarm ve kaçırmalar da gösterilir.</caption>
          <thead><tr>{['Yeni test', 'Kayıt / etiketli anomali', 'V2 · P / R', 'V1 · P / R', 'HGB · P / R', 'V2 yanlış / kaçan'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead>
          <tbody className="divide-y">{data.cohorts.map(c => {
            const a = c.methods.joint_catboost.metrics, b = c.methods.v1_joint_catboost.metrics, h = c.methods.joint_hgb.metrics
            return <tr key={c.seed}><th scope="row" className="p-2 font-medium">{c.kind === 'finrca' ? 'FinRCA' : 'SynB2B'} {String(c.seed).slice(-2)}</th><td className="p-2">{c.cases.toLocaleString('tr-TR')} / {c.positives.toLocaleString('tr-TR')}</td><td className="p-2 font-medium">{percent(a.precision)} / {percent(a.recall)}</td><td className="p-2">{percent(b.precision)} / {percent(b.recall)}</td><td className="p-2">{percent(h.precision)} / {percent(h.recall)}</td><td className="p-2">{a.fp} / {a.fn}</td></tr>
          })}</tbody>
        </table></div>
        <p className="text-xs text-muted-foreground">Etiketli anomali oranı SynB2B’de %1,5; FinRCA’da %66,7. Precision bu oranlara bağlıdır; iki kaynağın yüzdeleri doğrudan başarı sıralaması değildir.</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm">Deney kapsamı ve model kimliği</summary><p className="mt-3 text-sm">Aynı eğitim ve kalibrasyon kayıtları, aynı eğitim bütçesi. 72 geçmiş/banka göstergesi ve gözlenme bilgisi eklendi. FinRCA’da tarihsel banka bağlamı doğrulanamadığından bu alanlar bilinmiyor bırakılır. Kalibrasyon önceki deneyden tekrar kullanıldı; test grupları yenidir. Eğitimde iki kaynağın etiketleri kullanıldı. Bir eğitim tohumu; genellenebilir üstünlük veya SOTA kanıtı değildir.</p><p className="mt-2 break-all text-xs">Model: {model.model_sha256}<br />Tek eşik: {model.threshold.toFixed(9)} · 232 girdi · Testten önce donduruldu.</p></details>
        <Review data={data} model={model} />
        <a href={base} download="ortak-finans-v2.json" className="text-sm underline">Karşılaştırma sonuçlarını indir</a>
      </div>
    }}</Loadable>
  </Section>
}

function Review({ data, model }: { data: Report; model: Model }) {
  const [cohort, setCohort] = useState('synb2b_2026102131')
  return <div className="space-y-3">
    <label className="block text-sm font-medium">V2 inceleme grubu
      <select className="ml-3 max-w-full rounded-md border bg-background p-2" value={cohort} onChange={e => setCohort(e.target.value)}>{data.cohorts.map(c => <option key={c.seed} value={`${c.kind}_${c.seed}`}>{c.kind === 'finrca' ? 'FinRCA' : 'SynB2B'} {String(c.seed).slice(-2)}</option>)}</select>
    </label>
    <Queue key={cohort} cohort={cohort} model={model} />
  </div>
}

function Queue({ cohort, model }: { cohort: string; model: Model }) {
  const [filter, setFilter] = useState('new_tp'), [page, setPage] = useState(1), [selected, setSelected] = useState<string | null>(null)
  const state = useApi<Cases>(`${base}/cases?cohort=${cohort}&outcome=${filter}&page=${page}&limit=8`)
  return <div className="space-y-3">
    <div aria-label="V2 vaka filtreleri" className="flex flex-wrap gap-2">{filters.map(([value, label]) => <Button key={value} variant={filter === value ? 'default' : 'outline'} aria-pressed={filter === value} onClick={() => { setFilter(value); setPage(1); setSelected(null) }}>{label}</Button>)}</div>
    <p className="text-xs text-muted-foreground">“Ek” ve “kaybedilen” kayıtlar, aynı yeni testte önceki ortak V1 modeliyle karşılaştırılır. Yayıncı etiketleri yalnız değerlendirme içindir; modele girdi değildir.</p>
    <Loadable state={state}>{data => {
      if (data.version !== version || data.cohort !== cohort || !same(data, model)) return <p role="alert">V2 vaka kimliği doğrulanamadı.</p>
      return <><p className="text-sm">{data.total.toLocaleString('tr-TR')} eşleşen kayıt</p><div className="overflow-x-auto"><table className="w-full min-w-[34rem] text-left text-sm" aria-label="V2 vaka incelemesi"><thead><tr>{['Kayıt', 'Gerçek etiket', 'V1 / V2 alarm', 'Skor', 'Açıklama'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead><tbody className="divide-y">{data.rows.map(r => <tr key={r.case_id}><th scope="row" className="p-2 font-medium">{r.case_id}</th><td className="p-2">{r.y ? 'Anomali' : 'Normal'}</td><td className="p-2">{r.previous_alarm ? 'Var' : 'Yok'} / {r.alarm ? 'Var' : 'Yok'}</td><td className="p-2">{r.score.toFixed(6)}</td><td className="p-2"><Button variant="outline" aria-label={`${r.case_id} V2 açıklaması`} onClick={() => setSelected(r.case_id)}>İncele</Button></td></tr>)}</tbody></table></div>{data.total === 0 && <p className="text-sm">Bu filtrede kayıt yok. Diğer tespitleri veya yanlış alarmları inceleyebilirsiniz.</p>}
        <div className="flex gap-2"><Button variant="outline" disabled={page === 1} onClick={() => { setPage(p => p - 1); setSelected(null) }}>Önceki</Button><Button variant="outline" disabled={page * 8 >= data.total} onClick={() => { setPage(p => p + 1); setSelected(null) }}>Sonraki</Button></div></>
    }}</Loadable>
    {selected && <ReasonView key={selected} cohort={cohort} identity={selected} model={model} />}
  </div>
}

function ReasonView({ cohort, identity, model }: { cohort: string; identity: string; model: Model }) {
  const state = useApi<Reason>(`${base}/explanation/${encodeURIComponent(cohort)}/${encodeURIComponent(identity)}`)
  return <div className="rounded-lg border p-4" aria-label="V2 işlem açıklaması"><h3 className="font-medium">{identity} · Kaynak kayıt ve model açıklaması</h3><Loadable state={state}>{data => {
    if (data.version !== version || data.case_id !== identity || data.cohort !== cohort || !same(data, model) || data.features.length !== 232 || !Number.isFinite(data.additivity_error) || data.additivity_error > 1e-7) return <p role="alert">V2 açıklaması model tahminini doğrulamıyor.</p>
    const ordered = [...data.features].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution))
    return <div className="mt-3 space-y-3">
      <p className="text-sm">Skor {data.score.toFixed(6)} · eşik {model.threshold.toFixed(6)}. Skor, doğrulanmış sahtecilik olasılığı değildir. Açıklama LLM kullanmaz.</p>
      <ul className="list-disc space-y-1 pl-5 text-sm">{data.observations.map(t => <li key={t}>{t}</li>)}</ul>
      <div className="overflow-x-auto"><table className="w-full min-w-[30rem] text-left text-sm" aria-label="V2 en etkili girdiler"><thead><tr><th className="p-2">Girdi</th><th className="p-2">Gözlenen değer</th><th className="p-2">Model katkısı</th></tr></thead><tbody>{ordered.slice(0, 10).map(f => <tr key={f.feature}><th scope="row" className="p-2 font-normal">{fieldName(f.feature)}</th><td className="p-2">{f.value === null ? 'Bilinmiyor' : f.value.toLocaleString('tr-TR', { maximumFractionDigits: 6 })}</td><td className="p-2">{f.contribution > 0 ? '+' : ''}{f.contribution.toFixed(4)}</td></tr>)}</tbody></table></div>
      <p className="text-xs text-muted-foreground">Pozitif katkı skoru yükseltir, negatif katkı düşürür; birim modelin log-odds ölçeğidir. 232 katkının toplamı tahmini doğrular; hata {data.additivity_error.toExponential(2)}. İlişki gösterir; nedensellik veya mevzuat kararı değildir.</p>
      <details><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtları göster</summary><div className="mt-2 grid gap-3 md:grid-cols-2">{data.source_records.map((record, i) => <dl key={i} className="rounded-md border p-3 text-sm">{Object.entries(record).map(([key, value]) => <div key={key} className="grid grid-cols-2 gap-2 border-b py-1 last:border-0"><dt className="text-muted-foreground">{recordLabels[key] || key}</dt><dd className="break-all">{recordValue(key, value)}</dd></div>)}</dl>)}</div></details>
      {data.related_history.length > 0 && <details><summary className="cursor-pointer text-sm font-medium">Karşılaştırılan geçmiş faturalar</summary><p className="mt-2 text-xs text-muted-foreground">Bu kayıtlar işlemden önce oluşmuştur. Karşılaştırma değerleri, modelin kullandığı kayıtlı girdilerle tekrar doğrulandı.</p><div className="mt-2 grid gap-3 md:grid-cols-2">{data.related_history.map((entry, i) => <div className="rounded-md border p-3" key={i}><p className="mb-2 text-sm font-medium">{entry.reasons.join(' · ')}</p><dl className="text-sm">{Object.entries(entry.record).map(([key, value]) => <div key={key} className="grid grid-cols-2 gap-2 border-b py-1 last:border-0"><dt className="text-muted-foreground">{recordLabels[key] || key}</dt><dd className="break-all">{recordValue(key, value)}</dd></div>)}</dl></div>)}</div></details>}
      <details><summary className="cursor-pointer text-sm font-medium">232 girdinin tamamı</summary><div className="mt-2 max-h-80 overflow-auto"><table className="text-left text-xs"><tbody>{ordered.map(f => <tr key={f.feature}><th className="p-2 font-normal">{fieldName(f.feature)}</th><td className="p-2">{f.value === null ? 'Bilinmiyor' : f.value.toFixed(6)}</td><td className="p-2">{f.contribution.toFixed(6)}</td></tr>)}</tbody></table></div></details>
    </div>
  }}</Loadable></div>
}
