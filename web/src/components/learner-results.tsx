import { useState } from 'react'
import { Loadable, Pagination, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useApi } from '@/hooks/use-api'
import { formatNumber, formatPercent, formatScore } from '@/lib/format'
import { invoiceFeatureLabels } from '@/lib/invoice-feature-labels'

type Method = 'catboost' | 'lightgbm' | 'xgboost'
type Point = 'precision92' | 'pooled_recall95'
type Metric = { precision: number; recall: number; f1: number; average_precision: number; review_fraction: number; tp: number; fp: number; fn: number }
type Cohort = { seed: number; rows: number; mean_metrics: Record<Point, Record<Method, Metric>>; t2_recall: Record<Point, Record<Method, number>>; runs: { seed: number; metrics: Record<Point, Record<Method, Metric>> }[] }
type Report = { version: string; selected_family: Method; model_seeds: number[]; train_rows: number; selection_rows: number; independent_calibration_rows: number; cohorts: Cohort[]; selection_ap: Record<Method, number>; macro: Record<Point, Record<Method, Metric>>; macro_t2_recall: Record<Point, Record<Method, number>>; delta_pp: Record<string, number>; paired_recall_delta: { recall: { low_pp: number; high_pp: number } }; gates: Record<string, boolean>; hypothesis_met: boolean }
type Row = { transaction_id: string; amount: number; fraud_topology: string; outcome: string; score: number; threshold: number; catboost_score: number; catboost_threshold: number }
type Cases = { version: string; selected_family: Method; cohort: number; point: Point; model_seed: number; filter: string; page: number; limit: number; total: number; rows: Row[] }
type Attribution = { score: number; threshold: number; expected_margin: number; raw_margin: number; additivity_error: number; tolerance: number; features: { feature: string; input_value: string | number | null; contribution: number }[] }
type Reason = { version: string; selected_family: Method; cohort: number; point: Point; transaction_id: string; model_seed: number; facts: { amount: number; payment_terms_days: number; buyer_id: string; supplier_id: string }; models: Record<Method, Attribution> }
const methods: Method[] = ['catboost', 'lightgbm', 'xgboost']
const names: Record<Method, string> = { catboost: 'CatBoost · güçlü kontrol', lightgbm: 'LightGBM', xgboost: 'XGBoost' }
const points: Record<Point, string> = { precision92: 'Ana profil · precision tamponu', pooled_recall95: 'Daha çok yakala · doğrulamada %95 recall' }
const filters = [['flagged', 'Alarmlar'], ['fp', 'Yanlış alarmlar'], ['fn', 'Kaçırılanlar'], ['new_tp', 'Yeni bulunanlar'], ['lost_tp', 'Kaybedilenler'], ['new_fp', 'Ek yanlış alarmlar'], ['removed_fp', 'Azalan yanlış alarmlar'], ['t2', 'Yakın tekrarlar'], ['all', 'Tümü']]
const gates: Record<string, string> = { new_family_selected: 'Yeni öğrenici geliştirme verisinde seçildi', calibration_precision92: 'Bütün ana aday doğrulama eşikleri precision ≥%92', each_network_precision90: 'Her test ağında ortalama precision ≥%90', macro_recall90: 'Makro recall ≥%90', recall_gain1pp: 'Güçlü kontrole göre recall en az +1 puan', recall_interval_above_zero: 'Recall kazancının koşullu aralığı sıfırın üzerinde', t2_not_lower: 'Yakın tekrar recall düşmedi', ap_loss_at_most_point1pp: 'AP kaybı en fazla 0,1 puan' }
const pct = (n: number) => formatPercent(n, 2)
const pp = (n: number) => `${n > 0 ? '+' : ''}${n.toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

function LearnerReason({ cohort, identity, point, onClose }: { cohort: number; identity: string; point: Point; onClose: () => void }) {
  const request = useApi<Reason>(`/api/research/learner-benchmark/explanation/${cohort}/${encodeURIComponent(identity)}?point=${point}`)
  const bad = request.data && (request.data.version !== 'learner_benchmark_v1' || request.data.cohort !== cohort || request.data.point !== point || request.data.transaction_id !== identity || request.data.model_seed !== 11)
  const state = { ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Öğrenici açıklaması seçilen işlem ve profille uyuşmuyor.') : request.error }
  const [method, setMethod] = useState<Method | null>(null)
  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
      <DialogHeader><DialogTitle>Bu işlemde modeller neye baktı?</DialogTitle><DialogDescription>{identity} · ağ {cohort} · model tohumu11 · {points[point]}. LLM kullanılmaz.</DialogDescription></DialogHeader>
      <Loadable state={state}>{data => {
        const selected = method || data.selected_family
        const model = data.models[selected]
        return <div className="space-y-4 text-sm">
          <p>Tutar {formatNumber(data.facts.amount)}, vade {data.facts.payment_terms_days} gün. {data.facts.buyer_id} → {data.facts.supplier_id}.</p>
          <div className="grid gap-3 sm:grid-cols-3">{methods.map(m => <div key={m} className="rounded-lg border p-3"><strong>{names[m]}</strong><p>{data.models[m].score >= data.models[m].threshold ? 'Alarm' : 'Alarm yok'}</p><p>Skor {formatScore(data.models[m].score)} / eşik {formatScore(data.models[m].threshold)}</p></div>)}</div>
          <div className="flex flex-wrap gap-2" aria-label="Öğrenici açıklama modeli">{methods.map(m => <Button key={m} variant={selected === m ? 'default' : 'outline'} aria-pressed={selected === m} onClick={() => setMethod(m)}>{names[m]}</Button>)}</div>
          <div className="grid gap-3 sm:grid-cols-2">{[true, false].map(positive => <section key={String(positive)} className="rounded-lg border p-3">
            <h3 className="mb-2 font-medium">{positive ? 'Skoru artıran girdiler' : 'Skoru azaltan girdiler'}</h3>
            <ul className="space-y-2">{model.features.filter(f => positive ? f.contribution > 0 : f.contribution < 0).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 5).map(f => <li key={f.feature} className="break-words">{invoiceFeatureLabels[f.feature] || f.feature}: {typeof f.input_value === 'string' ? f.input_value : formatNumber(f.input_value)} ({f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(4)})</li>)}</ul>
          </section>)}</div>
          <p className="text-muted-foreground">Her modelin kendi yerleşik TreeSHAP katkılarıdır; ham log-odds birimindedir. Nedensel veya hukuki gerekçe değildir. Etiket/senaryo açıklama girdisi değildir; skor kalibre edilmiş hile olasılığı değildir.</p>
          <details className="rounded-lg border p-3"><summary className="cursor-pointer font-medium">74 girdi ve skor doğrulaması</summary>
            <p className="my-3">Başlangıç {model.expected_margin.toFixed(6)} + katkılar = {model.raw_margin.toFixed(6)}. Toplam hatası {model.additivity_error.toExponential(2)}; hesap hassasiyeti sınırı {model.tolerance.toExponential(1)}. Sigmoid dönüşümü kayıtlı skorla doğrulandı.</p>
            <div className="overflow-x-auto"><table className="w-full min-w-[30rem] text-left" aria-label="Öğrenici model katkıları"><thead><tr><th className="p-2">Girdi</th><th className="p-2">Değer</th><th className="p-2">Katkı</th></tr></thead><tbody>{model.features.map(f => <tr key={f.feature}><th scope="row" className="p-2 font-normal">{f.feature}</th><td className="p-2">{typeof f.input_value === 'string' ? f.input_value : formatNumber(f.input_value)}</td><td className="p-2">{f.contribution.toFixed(6)}</td></tr>)}</tbody></table></div>
          </details>
        </div>
      }}</Loadable>
    </DialogContent>
  </Dialog>
}

function LearnerCases({ cohort, point, chosen }: { cohort: number; point: Point; chosen: Method }) {
  const [change, setChange] = useState('flagged'), [page, setPage] = useState(1), [identity, setIdentity] = useState<string | null>(null)
  const request = useApi<Cases>(`/api/research/learner-benchmark/cases?cohort=${cohort}&point=${point}&change=${change}&page=${page}&limit=10`)
  const bad = request.data && (request.data.version !== 'learner_benchmark_v1' || request.data.selected_family !== chosen || request.data.cohort !== cohort || request.data.point !== point || request.data.model_seed !== 11 || request.data.filter !== change)
  const state = { ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Öğrenici kuyruğu seçilen ağ, model veya profille uyuşmuyor.') : request.error }
  return <div className="space-y-3">
    <p className="text-sm">İşlem inceleme · {names[chosen]}, model tohumu11, {points[point]}. Üstteki profil seçimi bu kuyruğun ve açıklamanın eşiklerini de değiştirir.</p>
    <div className="flex flex-wrap gap-2" aria-label="Öğrenici hata filtresi">{filters.map(([key, label]) => <Button key={key} variant={change === key ? 'default' : 'outline'} onClick={() => { setChange(key); setPage(1); setIdentity(null) }}>{label}</Button>)}</div>
    <Loadable state={state}>{data => <>
      <div className="overflow-x-auto"><table className="w-full min-w-[40rem] text-left text-sm" aria-label="Öğrenici işlem kuyruğu"><caption className="mb-2 text-left">Ağ {cohort} · bu filtrede {data.total.toLocaleString('tr-TR')} işlem</caption><thead><tr>{['İşlem', 'Tutar', 'Kaynak etiketi', 'Seçilen skor / eşik', 'Kontrol skor / eşik', 'Açıklama'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{data.rows.map(r => <tr key={r.transaction_id}><th scope="row" className="p-2 font-normal">{r.transaction_id}</th><td className="p-2">{formatNumber(r.amount)}</td><td className="p-2">{r.fraud_topology || 'Sentetik normal'} · {r.outcome.toUpperCase()}</td><td className="p-2">{formatScore(r.score)} / {formatScore(r.threshold)}</td><td className="p-2">{formatScore(r.catboost_score)} / {formatScore(r.catboost_threshold)}</td><td className="p-2"><Button variant="outline" size="sm" onClick={() => setIdentity(r.transaction_id)}>İncele</Button></td></tr>)}</tbody></table>{!data.total && <p className="p-3 text-sm">Bu filtrede işlem yok.{chosen === 'catboost' && ['new_tp', 'lost_tp', 'new_fp', 'removed_fp'].includes(change) && ' Seçilen aile kontrolün kendisi olduğundan karar farkı oluşmaz.'}</p>}</div>
      <Pagination page={data.page} pageSize={data.limit} total={data.total} onPage={next => { setPage(next); setIdentity(null) }} />
    </>}</Loadable>
    {identity && <LearnerReason key={`${cohort}:${point}:${identity}`} cohort={cohort} point={point} identity={identity} onClose={() => setIdentity(null)} />}
  </div>
}

export function LearnerResults() {
  const request = useApi<Report>('/api/research/learner-benchmark')
  const bad = request.data && (request.data.version !== 'learner_benchmark_v1' || !methods.includes(request.data.selected_family) || request.data.train_rows !== 360000 || request.data.independent_calibration_rows !== 200000 || request.data.cohorts?.length !== 3 || request.data.model_seeds?.join(',') !== '11,22,33')
  const state = { ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Öğrenici deneyi beklenen sürüm ve veri rolleriyle uyuşmuyor.') : request.error }
  const [point, setPoint] = useState<Point>('precision92'), [cohort, setCohort] = useState(2026101853)
  return <Section title="Güncel fatura deneyi · üç güçlü öğrenici" description="Aynı 74 geçmiş girdisi ve 360.000 eğitim kaydı. Aile seçimi 200.000 geliştirme işleminde, eşik ayarı 200.000 ayrı yeni işlemde; son test 300.000 başka yeni işlemde.">
    <Loadable state={state}>{data => <div className="space-y-4">
      <Alert><AlertTitle>{data.selected_family === 'catboost' ? 'Geliştirme verisinde güçlü CatBoost kontrolü korundu' : data.hypothesis_met ? 'Önceden ilan edilen araştırma hedefi sağlandı' : 'Yeni aile seçildi; bütün başarı koşulları sağlanmadı'}</AlertTitle><AlertDescription>Seçilen tek aile: {names[data.selected_family]}. Ana eşikte kontrole göre recall farkı {pp(data.delta_pp.recall)} puan; koşullu %95 aralık {pp(data.paired_recall_delta.recall.low_pp)} … {pp(data.paired_recall_delta.recall.high_pp)}. Testte başka aile seçilmedi. Çalışan V3 modeli ve eşiği değişmedi.</AlertDescription></Alert>
      <div className="flex flex-wrap gap-2" aria-label="Öğrenici karar profili">{(Object.keys(points) as Point[]).map(p => <Button key={p} variant={point === p ? 'default' : 'outline'} aria-pressed={point === p} onClick={() => setPoint(p)}>{points[p]}</Button>)}</div>
      <div className="overflow-x-auto"><table className="w-full min-w-[42rem] text-left text-sm" aria-label="Öğrenici bütün modeller"><caption className="mb-2 text-left">{points[point]} · üç ağ ve üç model tohumunun eşit ortalaması</caption><thead><tr>{['Öğrenici', 'Precision', 'Recall', 'T2 recall', 'F1', 'AP', 'Alarm oranı'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{methods.map(method => { const m = data.macro[point][method]; return <tr key={method} className={method === data.selected_family ? 'bg-muted/50' : ''}><th scope="row" className="p-2 font-medium">{names[method]}{method === data.selected_family ? ' · seçilen' : ''}</th>{[m.precision, m.recall, data.macro_t2_recall[point][method], m.f1, m.average_precision, m.review_fraction].map((v, i) => <td key={i} className="p-2">{pct(v)}</td>)}</tr> })}</tbody></table></div>
      <p className="text-sm text-muted-foreground">Ağlar aynı yayıncının sentetik üreticisinden gelir; gerçek şirket/satış departmanı doğruluğu veya SOTA değildir. Yüksek recall profili doğrulamadaki hedefi gösterir; test garantisi değildir. Her iki profilin eşiği testten önce donduruldu.</p>
      <details className="rounded-lg border p-3 text-sm"><summary className="cursor-pointer font-medium">Seçim kanıtı, başarı koşulları ve ağ sonuçları</summary>
        <p className="my-3">Eşiklere bakılmadan, mevcut iki geliştirme ağı ve üç tohum ortalama AP ile seçim: {methods.map(m => `${names[m]} ${pct(data.selection_ap[m])}`).join(' · ')}. Aile seçildikten sonra iki yeni eşik ağı üretildi; aile yeniden seçilmedi.</p>
        <ul className="my-3 space-y-1">{Object.entries(data.gates).map(([key, passed]) => <li key={key}>{passed ? 'Sağlandı' : 'Sağlanmadı'} · {gates[key] || key}</li>)}</ul>
        <div className="overflow-x-auto"><table className="w-full min-w-[38rem] text-left" aria-label="Öğrenici test ağları"><caption className="mb-2 text-left">Seçili profil · P/R üç tohum ortalaması; hata sayıları yalnız model tohumu11, seçilen aile. Tohumların sayıları toplanmaz.</caption><thead><tr>{['Ağ', 'Seçilen P / R', 'T2 recall', 'TP / FP / FN'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{data.cohorts.map(c => { const m = c.mean_metrics[point][data.selected_family], one = c.runs.find(r => r.seed === 11)!.metrics[point][data.selected_family]; return <tr key={c.seed}><th scope="row" className="p-2 font-normal">{c.seed}</th><td className="p-2">{pct(m.precision)} / {pct(m.recall)}</td><td className="p-2">{pct(c.t2_recall[point][data.selected_family])}</td><td className="p-2">{one.tp} / {one.fp} / {one.fn}</td></tr> })}</tbody></table></div>
      </details>
      <div className="flex flex-wrap gap-2" aria-label="Öğrenici inceleme ağı">{data.cohorts.map(c => <Button key={c.seed} variant={cohort === c.seed ? 'default' : 'outline'} aria-pressed={cohort === c.seed} onClick={() => setCohort(c.seed)}>Ağ {c.seed}</Button>)}</div>
      <LearnerCases key={`${cohort}:${point}`} cohort={cohort} point={point} chosen={data.selected_family} />
      <a className="inline-block text-sm underline" href="/api/research/learner-benchmark" download="fatura-ogrenici-deneyi.json">Bütün aileler, tekrarlar ve başarı koşulları · raporu indir</a>
    </div>}</Loadable>
  </Section>
}
