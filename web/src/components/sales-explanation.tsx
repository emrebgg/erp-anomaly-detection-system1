import { useState } from 'react'
import { Loadable } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { useApi } from '@/hooks/use-api'
import { formatNumber, formatScore } from '@/lib/format'

type Contribution = { feature: string; input_value: number | string | null; contribution: number }
type Explanation = { version: string; model_seed: number; source_row: number; chosen: string; expected_margin: number; raw_margin: number; reconstructed_score: number; additivity_error: number; features: Contribution[] }
const LABELS: Record<string, string> = {
  Prod: 'Ürün kodu', log_quantity: 'Log miktar', log_value: 'Log tutar', log_unit: 'Log birim tutar',
  quantity_missing: 'Miktar eksikliği', value_missing: 'Tutar eksikliği', profile_known: 'V1 ürün profili mevcut',
  log_product_support: 'V1 ürün desteği (log)', reference_log_unit: 'V1 medyan birim tutar (log)',
  reference_log_quantity: 'V1 medyan miktar (log)', reference_log_value: 'V1 medyan tutar (log)',
  unit_log_gap: 'V1 birim tutar farkı (log)', unit_abs_z: 'V1 mutlak birim tutar sapması',
  quantity_log_gap: 'Miktarın ürün medyanına farkı', value_log_gap: 'Tutarın ürün medyanına farkı',
  distribution_known: 'Yeni ürün dağılımı mevcut', log_distribution_support: 'Yeni ürün desteği (log)',
  unit_percentile: 'Ürün içinde birim tutar yüzdeliği', quantity_percentile: 'Ürün içinde miktar yüzdeliği',
  unit_iqr_z: 'Birim tutarın IQR ölçekli farkı', unit_lower_gap: 'Alt fiyat yüzdeliğine fark',
  unit_upper_gap: 'Üst fiyat yüzdeliğine fark', nearest_unit_gap: 'En yakın birim tutara uzaklık',
  neighbor_unit_radius: 'Yakın en fazla on birim tutara uzaklık', conditional_known: 'Miktar grubu referansı mevcut',
  log_conditional_support: 'Miktar grubu desteği (log)', conditional_unit_gap: 'Miktar grubuna göre birim tutar farkı',
  conditional_unit_z: 'Miktar grubuna göre ölçekli fark',
}
const signed = (n: number) => `${n >= 0 ? '+' : ''}${n.toLocaleString('tr-TR', { minimumFractionDigits: 4, maximumFractionDigits: 4 })}`

export function SalesExplanation({ sourceRow }: { sourceRow: number }) {
  const [open, setOpen] = useState(false)
  const request = useApi<Explanation>(open ? `/api/research/sales-audit-v2/explanation/${sourceRow}` : null)
  const mismatch = request.data && (request.data.version !== 'sales_audit_v2_explanations_v1' || request.data.model_seed !== 11 || request.data.source_row !== sourceRow)
  const state = { ...request, data: request.error || mismatch ? undefined : request.data,
    error: mismatch ? new Error('Model katkısı beklenen kayıtla uyuşmuyor.') : request.error }
  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger asChild><Button variant="outline" size="sm" className="mt-2">Model katkıları</Button></DialogTrigger>
    <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
      <DialogHeader><DialogTitle>Satış raporu {sourceRow} · model katkıları</DialogTitle><DialogDescription>Sabit tohum11’in gerçekten kullandığı girdiler ve TreeSHAP katkıları. Diğer tohumların veya karar eşiklerinin açıklaması değildir.</DialogDescription></DialogHeader>
      <Loadable state={state}>{data => <div className="flex min-w-0 flex-col gap-4 text-sm">
        <Alert><AlertTitle>Skor katkısı; hile kanıtı değil</AlertTitle><AlertDescription>Pozitif katkı model skorunu artırır; negatif katkı azaltır. Bunlar nedensel etki veya mevzuat gerekçesi değildir. Sayılar modelin ham log-odds çıktısı birimindedir; yüzde değildir. Skor kalibre edilmiş hile olasılığı değildir.</AlertDescription></Alert>
        <dl className="grid grid-cols-2 gap-3"><div><dt className="text-muted-foreground">Başlangıç ham değeri</dt><dd>{signed(data.expected_margin)}</dd></div><div><dt className="text-muted-foreground">Katkılarla ham çıktı</dt><dd>{signed(data.raw_margin)}</dd></div><div><dt className="text-muted-foreground">Yeniden üretilen skor</dt><dd>{formatScore(data.reconstructed_score)}</dd></div><div><dt className="text-muted-foreground">Toplam doğrulama hatası</dt><dd>{data.additivity_error.toExponential(2)}</dd></div></dl>
        <div className="grid gap-4 sm:grid-cols-2">{[true, false].map(positive => {
          const rows = data.features.filter(row => positive ? row.contribution > 0 : row.contribution < 0).sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)).slice(0, 5)
          return <section className="rounded-lg border p-3" key={String(positive)}><h3 className="mb-2 font-medium">{positive ? 'Skoru artıran en güçlü katkılar' : 'Skoru azaltan en güçlü katkılar'}</h3><ul className="flex flex-col gap-2">{rows.map(row => <li key={row.feature} className="flex items-start justify-between gap-3"><span>{LABELS[row.feature] || row.feature}</span><span className="shrink-0 tabular-nums">{signed(row.contribution)}</span></li>)}</ul>{rows.length === 0 && <p>Bu yönde katkı yok.</p>}</section>
        })}</div>
        <details className="min-w-0 rounded-lg border p-3"><summary className="cursor-pointer font-medium">Bütün model girdileri ve katkılar</summary><p className="my-3 text-muted-foreground">Bazı girdiler logaritma, yüzdelik veya ölçekli farktır; ham fatura tutarı değildir. Eksik değer “–” ile gösterilir.</p><div className="overflow-x-auto"><table className="w-full min-w-[30rem] text-left" aria-label="Satış SHAP girdileri"><thead><tr><th className="p-2">Model girdisi</th><th className="p-2">Değer</th><th className="p-2">Katkı</th></tr></thead><tbody className="divide-y">{data.features.map(row => <tr key={row.feature}><th scope="row" className="p-2 font-normal">{LABELS[row.feature] || row.feature}</th><td className="p-2">{typeof row.input_value === 'string' ? row.input_value : formatNumber(row.input_value)}</td><td className="p-2 tabular-nums">{signed(row.contribution)}</td></tr>)}</tbody></table></div></details>
        <p className="text-xs text-muted-foreground">Başlangıç + bütün katkılar = ham model çıktısı. Bütün test kayıtlarında bu eşitlik ve ham çıktının kayıtlı skora dönüşmesi doğrulandı. Açıklama paketi değişmişse katkı gösterilmez.</p>
      </div>}</Loadable>
    </DialogContent>
  </Dialog>
}
