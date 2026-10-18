import { useState } from 'react'
import { Loadable } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatNumber, formatScore } from '@/lib/format'

type Item = { feature: string; input_value: number | string | null; contribution: number }
type Explanation = { version: string; analysis_id: string; transaction_id: string; selected_model: string; active_component: string; component_scores: Record<string, number>; expected_margin: number; raw_margin: number; reconstructed_score: number; threshold: number; flagged: boolean; additivity_error: number; features: Item[] }
const labels: Record<string, string> = {
  log_amount: 'İşlem tutarı (log)', payment_terms_days: 'Ödeme vadesi · gün', supplier_age_days_past: 'Satıcının gözlenen yaşı · gün', supplier_history_count: 'Satıcının önceki işlem sayısı',
  edge_amount_ratio_to_median: 'Tutarın ilişki medyanına oranı', edge_amount_zscore: 'Tutarın önceki ilişkiye göre sapması', edge_terms_delta: 'Vadenin önceki ortalamadan farkı',
  supplier_bank_changed: 'Satıcının hesabı değişti', edge_bank_changed: 'Alıcı/satıcı ilişkisinde hesap değişti', bank_prior_supplier_count: 'Hesabı önceden kullanan satıcı sayısı',
  edge_nearamount_7d_count: 'Son 7 günde yakın tutarlı işlem sayısı', supplier_history_30d_count: 'Satıcının 30 günlük işlem sayısı', supplier_buyers_30d_count: 'Satıcının 30 günlük alıcı sayısı',
  pair_history_90d_count: 'İlişkinin 90 günlük işlem sayısı', pair_history_7d_count: 'İlişkinin 7 günlük işlem sayısı', pair_recency_over_cadence: 'Son işlemin olağan sıklığa oranı',
  pair_prior_repeat_fraction: 'Önceki yakın tekrarların oranı', pair_last_amount_relative_gap: 'Önceki faturayla göreli tutar farkı', pair_closest_7d_relative_gap: '7 gündeki en yakın tutar farkı',
  pair_same_context_7d_relative_gap: 'Aynı vade/hesaptaki önceki tutar farkı', pair_same_context_7d_age_over_cadence: 'Benzer faturanın olağan sıklığa oranı',
  pair_closest_30d_relative_gap: '30 gündeki en yakın tutar farkı', supplier_category: 'Satıcı kategorisi', buyer_country: 'Alıcı ülkesi',
  buyer_history_count: 'Alıcının önceki işlem sayısı', buyer_age_days: 'Alıcının gözlenen yaşı · gün', buyer_recency_days: 'Alıcının son işleminden geçen gün',
  buyer_history_known: 'Alıcı geçmişi mevcut', supplier_recency_days: 'Satıcının son işleminden geçen gün', supplier_history_known: 'Satıcı geçmişi mevcut',
  edge_history_count: 'Alıcı/satıcı ilişkisinin önceki işlem sayısı', edge_age_days: 'İlişkinin gözlenen yaşı · gün', edge_recency_days: 'İlişkinin son işleminden geçen gün',
  edge_history_known: 'İlişki geçmişi mevcut', edge_amount_history_count: 'İlişkinin tutar referans sayısı', edge_amount_median: 'İlişkinin geçmiş medyan tutarı',
  edge_amount_std: 'İlişkinin geçmiş tutar standart sapması', edge_amount_p95: 'İlişkinin geçmiş %95 tutarı', edge_amount_context_known: 'Geçmiş tutar referansı mevcut',
  edge_terms_history_count: 'İlişkinin vade referans sayısı', edge_terms_mean: 'İlişkinin geçmiş ortalama vadesi', edge_terms_std: 'İlişkinin geçmiş vade standart sapması',
  edge_terms_context_known: 'Geçmiş vade referansı mevcut', bank_prior_buyer_count: 'Hesabı önceden kullanan alıcı sayısı', bank_history_known: 'Banka hesabının geçmişi mevcut',
  edge_nearamount_7d_min_relative_gap: '7 gündeki en küçük göreli tutar farkı', edge_nearamount_7d_context_known: '7 günlük yakın tutar bağlamı mevcut',
  edge_bank_prior_known: 'İlişkinin önceki hesabı biliniyor', supplier_bank_prior_known: 'Satıcının önceki hesabı biliniyor',
  supplier_history_30d_known: 'Satıcının 30 günlük geçmişi mevcut', supplier_buyers_30d_known: 'Satıcının 30 günlük alıcı geçmişi mevcut',
  buyer_new_supplier_count_7d: 'Alıcının 7 günlük yeni satıcı sayısı', buyer_new_supplier_count_7d_known: 'Alıcının yeni satıcı bağlamı mevcut',
  pair_gap_median_days: 'İlişkide işlemler arası medyan gün', pair_last_terms_match: 'Önceki faturayla aynı vade', pair_last_bank_match: 'Önceki faturayla aynı hesap',
  pair_closest_7d_known: '7 günlük benzer fatura mevcut', pair_closest_7d_age_days: '7 günlük benzer faturanın yaşı · gün',
  pair_closest_7d_terms_match: '7 günlük benzer faturayla aynı vade', pair_closest_7d_bank_match: '7 günlük benzer faturayla aynı hesap', pair_closest_7d_signed_gap: '7 günlük benzer faturaya işaretli fark',
  pair_same_context_7d_count: '7 gündeki aynı vade/hesap işlem sayısı', pair_same_context_7d_known: 'Aynı vade/hesap referansı mevcut', pair_same_context_7d_age_days: 'Aynı vade/hesap referans yaşı · gün',
  pair_closest_30d_known: '30 günlük benzer fatura mevcut', pair_closest_30d_age_days: '30 günlük benzer faturanın yaşı · gün',
  amount_missing: 'Tutar eksik', amount_negative: 'Tutar negatif', payment_terms_missing: 'Vade eksik', bank_missing: 'Hesap eksik',
  category_missing: 'Kategori eksik', country_missing: 'Ülke eksik', buyer_missing: 'Alıcı eksik', supplier_missing: 'Satıcı eksik',
}
const signed = (n: number) => `${n >= 0 ? '+' : ''}${n.toFixed(4)}`

export function InvoiceExplanation({ id, analysisId }: { id: string; analysisId: string }) {
  const [open, setOpen] = useState(false)
  const request = useApi<Explanation>(open ? `/api/invoice-benchmark/model-explanation/${encodeURIComponent(id)}?version=v3` : null)
  const mismatch = request.data && (request.data.version !== 'invoice_active_shap_v3' || request.data.transaction_id !== id || request.data.analysis_id !== analysisId)
  const state = { ...request, data: request.error || mismatch ? undefined : request.data, error: mismatch ? new Error('Fatura katkısı seçilen işlem veya analizle uyuşmuyor.') : request.error }
  return <section className="rounded-lg border p-3">
    <Button variant="outline" onClick={() => setOpen(!open)} aria-expanded={open}>LLM olmadan model açıklaması{open ? ' · kapat' : ''}</Button>
    {open && <div className="mt-3"><Loadable state={state}>{data => <div className="space-y-3 text-sm">
      <p className="font-medium">Bu işlem {data.flagged ? 'incelemeye ayrıldı' : 'incelemeye ayrılmadı'}: skor {formatScore(data.reconstructed_score)}, sabit eşik {formatScore(data.threshold)}.</p>
      {data.selected_model === 'aug_t2_max' ? <p>İki modelin yüksek skoru kullanılır. Bu kayıtta etkin model: <strong>{data.active_component === 't2_specialist' ? 'yakın tekrar uzmanı' : 'genel işlem modeli'}</strong>. Genel skor {formatScore(data.component_scores.aug_catboost_d6)}, uzman skoru {formatScore(data.component_scores.t2_specialist)}.</p> : <p>Kayıtlı deneyde seçilen model: <strong>{data.selected_model === 'aug_catboost_d6' ? 'genel işlem CatBoost modeli' : 'yakın tekrar uzmanı'}</strong>. Aşağıdaki gerçek katkılar doğrudan bu modelin kararını açıklar.</p>}
      <div className="grid gap-3 sm:grid-cols-2">{[true, false].map(positive => <section key={String(positive)} className="rounded-lg bg-muted/30 p-3"><h4 className="mb-2 font-medium">{positive ? 'Skoru artıran başlıca girdiler' : 'Skoru azaltan başlıca girdiler'}</h4><ul className="space-y-2">{data.features.filter(f => positive ? f.contribution > 0 : f.contribution < 0).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 5).map(f => <li key={f.feature}><span className="break-words">{labels[f.feature] || f.feature}</span>: {typeof f.input_value === 'string' ? f.input_value : formatNumber(f.input_value)} <span className="whitespace-nowrap">({signed(f.contribution)})</span></li>)}</ul></section>)}</div>
      <p className="text-xs text-muted-foreground">{data.selected_model === 'aug_t2_max' ? 'Katkılar bu girdide yüksek skoru veren bileşenin native TreeSHAP değerleridir; max birleşiminin genel SHAP açıklaması değildir. Diğer bileşene geçiş etkisini açıklamaz.' : 'Katkılar kayıtlı tek modelin native TreeSHAP değerleridir.'} Ham log-odds birimindedir; yüzde, nedensel etki veya hile kanıtı değildir. Kaynak etiketi ve senaryo gerekçe üretiminde kullanılmaz.</p>
      <details className="rounded-lg border p-3"><summary className="cursor-pointer font-medium">Bütün katkılar ve matematiksel doğrulama</summary><p className="my-2">Başlangıç {signed(data.expected_margin)} + katkılar = ham çıktı {signed(data.raw_margin)}. Sigmoid dönüşümü = kayıtlı model skoru. Toplam hatası {data.additivity_error.toExponential(2)}.</p><div className="overflow-x-auto"><table className="w-full min-w-[32rem] text-left" aria-label="Fatura SHAP girdileri"><thead><tr>{['Girdi', 'Değer', 'Katkı'].map(s => <th key={s} className="p-2">{s}</th>)}</tr></thead><tbody>{data.features.map(f => <tr key={f.feature}><th scope="row" className="p-2 font-normal">{labels[f.feature] || f.feature}</th><td className="p-2">{typeof f.input_value === 'string' ? f.input_value : formatNumber(f.input_value)}</td><td className="p-2">{signed(f.contribution)}</td></tr>)}</tbody></table></div></details>
    </div>}</Loadable></div>}
  </section>
}
