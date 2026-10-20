import { useState } from 'react'

import { Loadable, Section, StatTile } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatNumber, formatPercent } from '@/lib/format'
import { finrcaFeatureLabels as featureLabels } from '@/lib/finrca-feature-labels'

type Split = 'test' | 'challenge_test'
type Method = 'publisher_ml' | 'catboost'
type Metric = { rows: number; positives: number; binary_precision: number; binary_recall: number; binary_f1: number; macro_f1: number; exact_accuracy: number; tp: number; fp: number; fn: number; tn: number }
type ClassMetric = { precision: number; recall: number; 'f1-score': number; support: number }
type Run = { split: Split; method: Method; seed: number; metrics: Metric & { per_class: Record<string, ClassMetric> }; direct_vendor_purged: Metric }
type Report = { version: string; feature_count: number; primary_macro_f1_delta_pp: number; selected: Record<Method, { candidate: string; family?: string }>; summary: Record<Split, Record<Method, Metric>>; runs: Run[]; success: Record<string, boolean>; routing_audit: { counts: Record<string, number>; direct_vendor_overlap: Record<string, number> } }
type Case = { case_id: string; actual: string; predicted: string; publisher_prediction: string; outcome: string; score: number }
type Cases = { version: string; split: Split; filter: string; page: number; limit: number; total: number; model_seed: number; rows: Case[] }
type Feature = { feature: string; input_value: string | number | null; contribution: number; definition: string; source_tables: string; feature_type: string; missing_handling: string }
type Reason = { version: string; split: Split; case_id: string; model_seed: number; predicted: string; reference: string; actual: string; score: number; additivity_error: number; expected_margin_gap: number; raw_margin_gap: number; features: Feature[]; route: { primary_entity_type: string; primary_entity_id: string } }
const labels = ['Mükerrer fatura', 'Sipariş–fatura tutar farkı', 'Miktar farkı', 'Yanlış satıcı bağlantısı', 'Geçerli faturası olmayan ödeme', 'İki kez ödenen fatura', 'Kısmi ödeme / kalan bakiye', 'Onay akışı hatası', 'Muhasebe kaydı farkı', 'Yanlış muhasebe dönemi', 'Satıcı bilgisi değişim uyuşmazlığı', 'Bankada görünmeyen ERP ödemesi', 'ERP’de görünmeyen banka işlemi', 'Banka–ERP tutar farkı', 'Yanlış ödeme–banka eşleşmesi']
const category = (name: string) => name === 'NO_FAILURE' ? 'Hata yok / geçerli istisna' : labels[Number(name.slice(1, 3)) - 1] || name
const pct = (n: number) => formatPercent(n, 2)
const methods: Method[] = ['publisher_ml', 'catboost']
const names = { publisher_ml: 'Yayıncı ML · yerel tekrar', catboost: 'CatBoost · bizim karşılaştırmamız' }
function inputValue(feature: Feature) {
  const value = feature.input_value
  if (value === null || value === '__MISSING__') return 'Eksik / belirsiz'
  if (feature.feature_type === 'binary') return value === 1 ? 'Evet' : value === 0 ? 'Hayır' : 'Belirsiz'
  return typeof value === 'number' ? formatNumber(value) : value
}

function ReasonDialog({ split, identity, onClose }: { split: Split; identity: string; onClose: () => void }) {
  const request = useApi<Reason>(`/api/research/finrca/explanation/${split}/${encodeURIComponent(identity)}`)
  const bad = request.data && (request.data.version !== 'finrca_comparison_v1' || request.data.split !== split || request.data.case_id !== identity || request.data.model_seed !== 11)
  const state = { ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Açıklama seçilen vakayla uyuşmuyor.') : request.error }
  return <Dialog open onOpenChange={open => { if (!open) onClose() }}><DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
    <DialogHeader><DialogTitle>Bu mutabakat kararı nasıl oluştu?</DialogTitle><DialogDescription>{identity} · {split} · CatBoost, tohum 11. LLM kullanılmaz.</DialogDescription></DialogHeader>
    <Loadable state={state}>{data => <div className="space-y-4 text-sm">
      <p><strong>{category(data.predicted)}</strong>. Veri etiketi: {category(data.actual)}. İncelenen kayıt: {data.route.primary_entity_id} ({data.route.primary_entity_type}).</p>
      <div className="grid gap-2 sm:grid-cols-4">{[['invoice', 'Fatura'], ['po', 'Sipariş'], ['payment', 'Ödeme'], ['bank', 'Banka işlemi']].map(([prefix, label]) => {
        const amount = data.features.find(f => f.feature === prefix + (prefix === 'invoice' || prefix === 'po' ? '_total' : '_amount'))
        const currency = data.features.find(f => f.feature === prefix + '_currency')
        return <div key={prefix} className="rounded-lg border p-3"><span className="block text-xs text-muted-foreground">Temsilci {label.toLocaleLowerCase('tr-TR')} tutarı</span><strong className="font-medium">{amount ? inputValue(amount) : 'Eksik'} {currency?.input_value === '__MISSING__' ? '' : currency?.input_value}</strong></div>
      })}</div>
      <p>Katkılar, <strong>{category(data.predicted)}</strong> kararını <strong>{category(data.reference)}</strong> seçeneğine göre açıklar. Pozitif katkı ilk kararı destekler. Girdiler kayıtlardan hesaplanır; veri etiketi modele verilmez.</p>
      <div className="grid gap-3 sm:grid-cols-2">{[true, false].map(positive => <section className="rounded-lg border p-3" key={String(positive)}>
        <h3 className="mb-3 font-medium">{positive ? 'Kararı destekleyen girdiler' : 'Diğer seçeneği destekleyen girdiler'}</h3>
        <ul className="space-y-3">{data.features.filter(f => positive ? f.contribution > 0 : f.contribution < 0).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 5).map(f => <li key={f.feature} className="break-words"><strong className="font-medium">{featureLabels[f.feature] || f.feature}</strong>: {inputValue(f)} ({f.contribution >= 0 ? '+' : ''}{f.contribution.toFixed(4)})<span className="block text-xs text-muted-foreground">Kaynak tablolar: {f.source_tables}</span></li>)}</ul>
      </section>)}</div>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer">Hesabın doğrulanması ve bütün girdiler</summary><p className="mt-3">{data.features.length} katkı + başlangıç değeri = modelin iki sınıf arasındaki ham skor farkı ({data.raw_margin_gap.toFixed(6)}). Yeniden kurma hatası {data.additivity_error.toExponential(2)}. Bu katkılar nedensellik veya mevzuat ihlali kanıtı değildir.</p><ul className="mt-3 space-y-2">{data.features.map(f => <li className="break-words" key={f.feature}>{featureLabels[f.feature] || f.feature}: {inputValue(f)} / {f.contribution.toFixed(6)}<span className="block text-xs text-muted-foreground">{f.definition} · Eksik değer tanımı: {f.missing_handling}</span></li>)}</ul></details>
      <p className="text-xs text-muted-foreground">Vakayı incelemek için başlangıç kaydı veri setince verilir. Bu deney bütün defteri tarayıp vakayı kendiliğinden keşfetme başarısını ölçmez. Skor, kalibre edilmiş hile olasılığı değildir.</p>
    </div>}</Loadable>
  </DialogContent></Dialog>
}

function CaseQueue({ split }: { split: Split }) {
  const [outcome, setOutcome] = useState('flagged')
  const [page, setPage] = useState(1)
  const [identity, setIdentity] = useState<string | null>(null)
  const request = useApi<Cases>(`/api/research/finrca/cases?split=${split}&outcome=${outcome}&page=${page}&limit=10`)
  const bad = request.data && (request.data.split !== split || request.data.filter !== outcome || request.data.page !== page || request.data.version !== 'finrca_comparison_v1')
  return <div className="space-y-3">
    <div className="flex flex-wrap gap-2" aria-label="Mutabakat vaka filtresi">{Object.entries({ flagged: 'Alarmlar', fp: 'Yanlış alarmlar', fn: 'Kaçırılan hatalar', wrong_type: 'Hata var, türü yanlış', all: 'Bütün vakalar' }).map(([key, label]) => <Button key={key} variant={outcome === key ? 'default' : 'outline'} aria-pressed={outcome === key} onClick={() => { setOutcome(key); setPage(1); setIdentity(null) }}>{label}</Button>)}</div>
    <Loadable state={{ ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Vaka yanıtı seçilen filtreyle uyuşmuyor.') : request.error }}>{data => <>
      <p className="text-sm">{formatInteger(data.total)} vaka · CatBoost, tohum 11. Kaynak etiketi yalnız sonucu değerlendirmek için gösterilir.</p>
      <div className="overflow-x-auto"><table aria-label="FinRCA vaka kuyruğu" className="w-full min-w-[42rem] text-left text-sm"><caption className="mb-2 text-left">Satırı açarak modelin kullandığı kayıt göstergelerini inceleyin.</caption><thead><tr>{['Vaka', 'Veri etiketi', 'Model kararı', 'Yayıncı ML kararı', 'Açıklama'].map(label => <th className="p-2" key={label}>{label}</th>)}</tr></thead><tbody className="divide-y">{data.rows.map(row => <tr key={row.case_id}><th scope="row" className="p-2 font-medium">{row.case_id}</th><td className="p-2">{category(row.actual)}</td><td className="p-2">{category(row.predicted)}</td><td className="p-2">{category(row.publisher_prediction)}</td><td className="p-2"><Button variant="outline" size="sm" aria-label={`${row.case_id} açıklamasını aç`} onClick={() => setIdentity(row.case_id)}>İncele</Button></td></tr>)}</tbody></table></div>
      {data.total === 0 && <p className="rounded-lg border p-3 text-sm">Bu bölüm ve filtrede vaka yok.</p>}
      <div className="flex items-center gap-3"><Button variant="outline" disabled={page === 1} onClick={() => { setPage(p => p - 1); setIdentity(null) }}>Önceki</Button><span className="text-sm">Sayfa {page} / {Math.max(1, Math.ceil(data.total / data.limit))}</span><Button variant="outline" disabled={page * data.limit >= data.total} onClick={() => { setPage(p => p + 1); setIdentity(null) }}>Sonraki</Button></div>
    </>}</Loadable>
    {identity && <ReasonDialog split={split} identity={identity} onClose={() => setIdentity(null)} />}
  </div>
}

export function FinrcaResults() {
  const request = useApi<Report>('/api/research/finrca')
  const [split, setSplit] = useState<Split>('test')
  const bad = request.data && (request.data.version !== 'finrca_comparison_v1' || request.data.feature_count !== 147 || !request.data.summary?.test?.catboost || !request.data.summary?.challenge_test?.publisher_ml)
  const state = { ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('FinRCA raporu beklenen sürüm ve veri kapsamıyla uyuşmuyor.') : request.error }
  return <Section title="Fatura–ödeme mutabakatı · FinRCA" description="Yeni veri seti: 14 ilişkili tablo, 15 hata türü ve geçerli istisnalar. Tamamı sentetik.">
    <Loadable state={state}>{data => {
      const current = data.summary[split]
      const seed11 = data.runs.find(r => r.split === split && r.method === 'catboost' && r.seed === 11)!
      return <div className="space-y-4">
        <p className="text-sm">Sipariş, fatura, onay, ödeme, muhasebe ve banka kayıtları birlikte incelenir. Yayıncının 22 adaylı ML araması ile dört CatBoost adayı yalnız eğitim/doğrulamada seçildi; modeller sabitlendikten sonra testler ölçüldü.</p>
        <div className="flex flex-wrap gap-2" aria-label="FinRCA test bölümü">{(['test', 'challenge_test'] as Split[]).map(s => <Button key={s} variant={split === s ? 'default' : 'outline'} aria-pressed={split === s} onClick={() => setSplit(s)}>{s === 'test' ? 'Ana test · 439 vaka' : 'Ayrı challenge · 203 vaka'}</Button>)}</div>
        <div className="grid gap-3 sm:grid-cols-3"><StatTile label="CatBoost · precision" value={pct(current.catboost.binary_precision)} hint="Üç eğitim tohumu ortalaması" /><StatTile label="CatBoost · recall" value={pct(current.catboost.binary_recall)} hint="Hatanın varlığını tespit etme" /><StatTile label="16 sınıf · macro F1" value={pct(current.catboost.macro_f1)} hint="Hata türünü doğru ayırma" /></div>
        <div className="overflow-x-auto"><table aria-label="FinRCA model karşılaştırması" className="w-full min-w-[32rem] text-left text-sm"><caption className="mb-2 text-left">Aynı {data.feature_count} girdi ve aynı bölümler · üç eğitim tohumu ortalaması</caption><thead><tr>{['Yöntem', 'Precision', 'Recall', 'F1', 'Macro F1'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{methods.map(method => <tr className="border-t" key={method}><th scope="row" className="p-2 font-medium">{names[method]}</th>{['binary_precision', 'binary_recall', 'binary_f1', 'macro_f1'].map(key => <td className="p-2" key={key}>{pct(current[method][key as keyof Metric])}</td>)}</tr>)}</tbody></table></div>
        <p className="rounded-lg border p-3 text-sm">Ana testte macro F1 farkı: <strong>{data.primary_macro_f1_delta_pp > 0 ? '+' : ''}{data.primary_macro_f1_delta_pp.toFixed(2)} yüzde puan</strong>. Önceden belirlenen +1 puan hedefi {data.success.macro_f1_gain_at_least_1pp ? 'karşılandı' : 'karşılanmadı'}. Bu, yerel yeniden çalıştırılan güçlü modele göre farktır; akademik üstünlük veya gerçek şirkete genelleme kanıtı değildir.</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-medium">Veri sınırları, satıcı ayrımı ve hata türleri</summary><div className="mt-3 space-y-3 text-sm">
          <p>1.192 eğitim / 416 doğrulama / 439 test / 203 challenge vakası. Vakalar ayrı; bozulmuş kayıtlarda bazı satıcılar ortak. Tam veri tabanı ortak bir geçmiş anı gösterir. Başlangıç kaydı veri setinden verilir; bütün defterde otomatik vaka keşfi ölçülmez. Üç eğitim tohumu aynı vakaları kullanır.</p>
          <p>Ortak doğrudan satıcıları dışarıda bırakan ek görünüm ({seed11.direct_vendor_purged.rows} vaka, tohum 11): precision {pct(seed11.direct_vendor_purged.binary_precision)}, recall {pct(seed11.direct_vendor_purged.binary_recall)}. Satıcısı doğrudan çözülemeyen banka/muhasebe vakaları dışarıda; bütün ilişki ağının bağımsızlığı doğrulanmış değildir.</p>
          <p>Seçilen yerel temel model: {data.selected.publisher_ml.candidate}. Esas ölçü hata türü macro F1; precision/recall yalnız hata var/yok kararı içindir. Kaynak yayının toplu sonucu önceden biliniyordu; yerel test etiketleri seçimde kullanılmadı. Teste bakarak yeni model veya eşik seçilmedi.</p>
          <div className="overflow-x-auto"><table className="w-full min-w-[36rem] text-left"><caption className="mb-2 text-left">CatBoost, tohum 11 · her hata türünde başarı</caption><thead><tr>{['Tür', 'Vaka', 'Precision', 'Recall', 'F1'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead><tbody className="divide-y">{Object.entries(seed11.metrics.per_class).filter(([name]) => name.startsWith('F') || name === 'NO_FAILURE').map(([name, m]) => <tr key={name}><th scope="row" className="p-2 font-normal">{category(name)}</th><td className="p-2">{m.support}</td><td className="p-2">{pct(m.precision)}</td><td className="p-2">{pct(m.recall)}</td><td className="p-2">{pct(m['f1-score'])}</td></tr>)}</tbody></table></div>
        </div></details>
        <CaseQueue split={split} key={split} />
        <div className="flex flex-wrap gap-4 text-sm"><a className="underline" href="https://github.com/PratikGhawate/FinRCA-AI-Bench" target="_blank" rel="noreferrer">FinRCA açık kaynağı ve MIT lisansı</a><a className="underline" href="/api/research/finrca" download="finrca-rapor.json">Bütün tekrarları indir</a></div>
      </div>
    }}</Loadable>
  </Section>
}
