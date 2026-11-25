import type { LocalSensitivity } from '@/lib/api/library'

const labels: Record<string, string> = {
  amount: 'Tutar', bid_price: 'Teklif bedeli', currency: 'Para birimi',
  lot_bidscount: 'Teklif sayısı', single_bid: 'Tek teklif göstergesi',
  bid_to_estimate: 'Teklif / tahmini bedel', final_to_estimate: 'Sonuç / tahmini bedel',
  tender_year: 'İhale yılı', supplier_bank_changed: 'Tedarikçi banka değişimi',
  country: 'Ülke', tender_finalprice: 'Sonuç bedeli', tender_estimatedprice: 'Tahmini ihale bedeli',
  lot_estimatedprice: 'Tahmini kısım bedeli', supplier_age_days: 'Tedarikçi yaşı (gün)',
  buyer_supplier_transaction_count: 'Alıcı ve tedarikçi arasındaki işlem sayısı',
  'relative_amount:supplier_bank_account': 'Banka hesabı referansına göre göreli tutar',
}
const score = (value: number | string) => Number(value).toLocaleString('tr-TR', { maximumFractionDigits: 6 })
const values = (value: Record<string, number | string>) => Object.entries(value)
  .filter(([key]) => !key.startsWith('missingindicator_'))
  .map(([key, v]) => {
    if (key.includes('=')) return key.slice(key.indexOf('=') + 1)
    const number = key.endsWith('_year') ? String(v) : score(v)
    return `${labels[key] ?? key}: ${Number(value['missingindicator_' + key]) === 1 ? `girdi eksik; modele verilen değer ${number}` : number}`
  })
  .join(' · ') || 'Öğrenmede kodlanan kategori yok'

export function ModelSensitivity({ value }: { value?: LocalSensitivity }) {
  if (!value) return null
  return (
    <section className="space-y-3 rounded-lg border border-brass/30 bg-brass-soft/20 p-3" aria-label="Model alan duyarlılığı">
      <h5 className="text-sm font-bold text-ink">Model hangi alanlara duyarlı?</h5>
      <p className="text-xs leading-relaxed text-muted">Her alan ayrı ayrı öğrenme referansıyla değiştirildi; aynı modelin puan farkı ölçüldü. Özgün kayıt değişmedi. Bu deney gerçek işlem değişikliği veya kesin neden değildir; farklar toplanmaz.</p>
      {value.state === 'no_single_field_response' && <p className="text-xs text-ink-2">Tek alanın referansla değiştirilmesi puanı değiştirmedi. Bu yöntemle alan gerekçesi belirlenemedi.</p>}
      {value.fields.map((field) => (
        <div key={field.field} className="min-w-0 space-y-2 rounded-md bg-surface p-3 text-xs">
          <p className="break-words font-bold text-ink">{labels[field.field] ?? field.field}</p>
          <dl className="grid gap-2 sm:grid-cols-2">
            <div className="min-w-0"><dt className="text-muted">Model girdisi</dt><dd className="mt-1 break-words font-mono">{values(field.observed)}</dd></div>
            <div className="min-w-0"><dt className="text-muted">Öğrenme referansı</dt><dd className="mt-1 break-words font-mono">{values(field.reference)}</dd></div>
            <div><dt className="text-muted">Referansla model puanı</dt><dd className="mt-1 font-mono">{score(field.score_with_reference)}</dd></div>
            <div><dt className="text-muted">Gözlenen alanın puan farkı</dt><dd className="mt-1 font-mono">{Number(field.score_delta) > 0 ? '+' : ''}{score(field.score_delta)}</dd></div>
          </dl>
          <p className="text-muted">Gözlenen alan, referansa göre puanı {field.direction === 'raises_score' ? 'yükseltiyor' : 'düşürüyor'}.</p>
        </div>
      ))}
    </section>
  )
}
